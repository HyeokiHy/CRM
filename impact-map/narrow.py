"""두 버전의 소스를 비교해, 바뀐 것이 어디까지 영향을 줄 수 있는지 정한다.

확실히 좁힐 수 있는 경우만 좁힌다. 모르는 모양의 변경은 클래스 전체나 전체 실행으로 넓힌다.
"""
import ast, re

# ---------- 자바 ----------
BEANS = {"Service", "RestController", "Component", "Repository"}
MAPPINGS = {f"{v}Mapping" for v in ("Get", "Post", "Put", "Patch", "Delete")}
# 새 코드에 붙어 있어도 다른 코드의 실행에 끼어들지 않는 애너테이션. 여기에 없으면 전체를 실행한다.
SAFE_ON_TYPE = BEANS | {"RequestMapping", "Entity", "Table", "Embeddable", "Immutable", "Transactional", "SuppressWarnings"}
SAFE_ON_METHOD = MAPPINGS | {"Transactional", "Override", "Query", "Modifying", "Lock", "SuppressWarnings"}
SAFE_PARENTS = {"java.lang.Comparable", "java.io.Serializable", "org.springframework.data.repository.Repository",
                "org.springframework.data.jpa.repository.JpaRepository"}


def short(i):
    cls, _, method = i.partition("#")
    cls = cls.rsplit(".", 1)[-1]
    return f"{cls}.{method.split('(')[0]}()" if method else cls


def fixed(http):
    """주소에서 변수가 나오기 전까지. 'GET /api/deals/{id}' → '/api/deals'"""
    return http.split(" ", 1)[-1].split("{")[0].rstrip("/")


def overlaps(a, b):
    a, b = fixed(a) + "/", fixed(b) + "/"
    return a.startswith(b) or b.startswith(a)


def same_address(a, b):
    """한 요청이 두 주소에 모두 맞을 수 있는지."""
    a, b = (x.split(" ", 1)[-1].strip("/").split("/") for x in (a, b))
    return len(a) == len(b) and all(x == y or "{" in x + y for x, y in zip(a, b))


def java(old, new):
    """(전체를 실행할 이유들, 바뀐 메서드들, 선언이 바뀐 타입들 {id: 애너테이션이 바뀌었는지}).

    메서드와 타입은 기준 버전에 있는 것만 돌려준다. 새로 생긴 것은 실행 기록이 없으므로, 기존 코드에 줄 수 있는 영향으로 바꿔 돌려준다.
    """
    ot, nt, om, nm = old["shape"]["types"], new["shape"]["types"], old["shape"]["methods"], new["shape"]["methods"]
    http = {m["id"]: m["http"] for m in old["methods"] if m["http"]}
    new_http = {m["id"]: m["http"] for m in new["methods"] if m["http"]}
    tables = {t["table"] or short(t["id"]) for t in old["types"] if "Entity" in t["ann"]}
    of = lambda ms: {c: [i for i in ms if i.split("#")[0] == c] for c in {i.split("#")[0] for i in ms}}
    olds, news = of(om), of(nm)
    everything, methods, types = [], set(), {}

    def declared(t, marks=False):
        types[t] = types.get(t, False) or marks

    # 새 타입: 스스로 끼어들지 않으면, 바뀐 기존 코드나 새 테스트를 거쳐야만 실행된다
    for t in nt.keys() - ot.keys():
        s, mine = nt[t], news.get(t, [])
        table = next(x["table"] for x in new["types"] if x["id"] == t) or short(t)
        why = None
        if odd := set(s["ann"]) - SAFE_ON_TYPE:
            why = f"@{min(odd)}"
        elif odd := set(s["parents"]) - SAFE_PARENTS:
            why = f"{short(min(odd))} 상속"
        elif odd := {a for i in mine for a in nm[i]["ann"]} - SAFE_ON_METHOD:
            why = f"@{min(odd)}"
        elif set(s["ann"]) & BEANS and (any("#<init>(" in i and not nm[i]["wires"] for i in mine) or any(f.startswith("{") for f in s["fields"])):
            why = "앱 시작 때 실행되는 코드"
        elif "Entity" in s["ann"] and table.lower() in {x.lower() for x in tables}:
            why = "이미 쓰는 테이블"
        elif any(overlaps(new_http[i], h) for i in mine if i in new_http for h in http.values()):
            why = "기존 API와 겹치는 주소"
        if why:
            everything.append(f"새 타입 {short(t)}: {why}")

    for t in ot.keys() - nt.keys():
        declared(t)
        methods |= set(olds.get(t, []))

    for t in ot.keys() & nt.keys():
        a, b = ot[t], nt[t]
        if a["head"] != b["head"]:
            declared(t, a["marks"] != b["marks"])
        for f in a["fields"].keys() | b["fields"].keys():
            x, y = a["fields"].get(f), b["fields"].get(f)
            if x == y or ((x is None or y is None) and (x or y)["quiet"]):
                continue
            declared(t, any(v and v["ann"] for v in (x, y)))
        gone, added = [i for i in olds.get(t, []) if i not in nm], [i for i in news.get(t, []) if i not in om]
        ctor = lambda ms: [i for i in ms if "#<init>(" in i]
        # 의존성을 받기만 하는 생성자는 새 의존성을 쓰는 메서드가 따로 바뀐다
        injected = set(a["ann"]) & set(b["ann"]) & BEANS and all(om[i]["wires"] for i in ctor(olds.get(t, []))) \
            and all(nm[i]["wires"] for i in ctor(news.get(t, []))) and ctor(gone) and ctor(added)
        if injected:
            gone, added = [i for i in gone if i not in ctor(gone)], [i for i in added if i not in ctor(added)]
        methods |= set(gone)
        for i in olds.get(t, []):
            if i in nm and om[i]["hash"] != nm[i]["hash"]:
                methods.add(i)
                if odd := set(om[i]["ann"]) ^ set(nm[i]["ann"]):
                    if odd - SAFE_ON_METHOD:
                        everything.append(f"{short(i)}: @{min(odd - SAFE_ON_METHOD)} 변경")
                if http.get(i) != new_http.get(i):
                    declared(t)
                    methods |= {j for j, h in http.items() if i in new_http and same_address(new_http[i], h)}
        for i in added:
            m, name = nm[i], i.split("#")[1].split("(")[0]
            if odd := set(m["ann"]) - SAFE_ON_METHOD:
                everything.append(f"새 메서드 {short(i)}: @{min(odd)}")
            if name == "<init>" and set(b["ann"]) & BEANS:
                everything.append(f"{short(t)} 생성자: 앱 시작 때 실행되는 코드")
            # 부르는 코드가 그대로여도 스프링, JSON 변환, 상속을 거쳐 실행될 수 있는 메서드
            property_ = re.match(r"(get|is|set)[A-Z]", name) and not m["private"] and not set(b["ann"]) & BEANS
            if i in new_http or m["inherits"] or name == "<init>" or name in b["components"] or property_:
                declared(t)
            if i in new_http:
                methods |= {j for j, h in http.items() if same_address(new_http[i], h)}
    return everything, methods, types


# ---------- 테스트 코드 ----------
# pytest-playwright가 이름으로 찾아 쓰는 fixture. 다시 정의하면 이름을 쓰지 않은 테스트에도 영향을 준다.
PLUGIN = re.compile(r"_.*|base_url|browser.*|connect_options|context|delete_output_dir|device|is_\w+|launch_browser|new_context|output_path|page|playwright")
WHOLE = "*"  # 어디에 영향을 주는지 알 수 없는 부분. 테스트 파일에 있으면 그 파일 전체로 본다.


class Unclear(Exception):
    pass


def words(node):
    """코드에 나오는 모든 이름. 문자열로 적은 이름("page, deal" 등)도 포함한다."""
    found = set()
    for n in ast.walk(node):
        for v in (getattr(n, k, None) for k in ("id", "attr", "arg", "name")):
            if isinstance(v, str):
                found.add(v)
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and len(n.value) < 200:
            found |= set(re.findall(r"[^\W\d]\w*", n.value))
    return found


def definitions(source):
    """({이름: 내용들}, {이름: 그 정의가 쓰는 이름들}, {import한 이름: 가져온 곳})"""
    body, uses, imports = {}, {}, {}

    def add(name, node):
        body.setdefault(name, []).append(ast.dump(node))
        uses.setdefault(name, set()).update(words(node))

    for n in ast.parse(source).body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            marks = " ".join(ast.dump(d) for d in n.decorator_list)
            fixture = "fixture" in marks
            wide = n.name.startswith("pytest_") or (fixture and ("autouse" in marks or "'name'" in marks or PLUGIN.fullmatch(n.name)))
            add(WHOLE if wide else n.name, n)
        elif isinstance(n, ast.ClassDef):
            head = ast.ClassDef(n.name, n.bases, n.keywords, [], n.decorator_list, getattr(n, "type_params", []))
            add(n.name, head)
            for m in n.body:
                plain = isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and not m.name.startswith("__")
                add(m.name if plain else n.name, m)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                if a.name == "*":
                    add(WHOLE, n)
                imports[(a.asname or a.name).split(".")[0]] = f"{'.' * getattr(n, 'level', 0)}{getattr(n, 'module', '')}:{a.name}:{a.asname}"
        elif isinstance(n, (ast.Assign, ast.AnnAssign)):
            for t in getattr(n, "targets", None) or [n.target]:
                names = [t] if isinstance(t, ast.Name) else t.elts if isinstance(t, ast.Tuple) else []
                known = names and all(isinstance(x, ast.Name) and x.id not in ("pytestmark", "pytest_plugins", "collect_ignore") for x in names)
                for name in [x.id for x in names] if known else [WHOLE]:
                    add(name, n)
        elif isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant):
            pass  # 설명 문자열
        else:
            add(WHOLE, n)
    return body, uses, imports


def python(old, new):
    """바뀐 테스트 코드를 쓰는 테스트 함수 {"파일::함수"}. {파일: 내용}으로 두 버전의 테스트 코드 전체를 받는다.

    이름으로만 잇는다. 이름이 같은 다른 것까지 고를 수 있지만 쓰는 테스트를 놓치지 않는다. 이을 수 없으면 Unclear.
    """
    try:
        before, after = ({f: definitions(s) for f, s in v.items()} for v in (old, new))
    except SyntaxError as e:
        raise Unclear("해석할 수 없는 테스트 코드") from e
    is_test = lambda f: re.fullmatch(r"test_.*\.py", f.rsplit("/", 1)[-1])
    modules = {f.rsplit("/", 1)[-1][:-3] for f in {**old, **new} if is_test(f)}
    if any(modules & set(re.split(r"[.:]", v)) for side in (before, after) for d in side.values() for v in d[2].values()):
        raise Unclear("다른 테스트 파일을 가져다 쓰는 테스트 코드")
    shared, local = set(), set()  # 공용 코드의 이름은 어디서나, 테스트 파일의 이름은 그 파일에서만 쓰인다

    def mark(f, names):
        for n in names:
            if n == WHOLE and not is_test(f):
                raise Unclear(f"{f}: 쓰는 테스트를 알 수 없는 부분")
            if n == WHOLE:
                local.update((f, x) for x in after.get(f, empty)[0])
            local.add((f, n)) if is_test(f) else shared.add(n)

    empty = ({}, {}, {})
    for f in {**old, **new}:
        a, b = before.get(f, empty), after.get(f, empty)
        differs = lambda k: {n for n in a[k].keys() | b[k].keys() if a[k].get(n) != b[k].get(n)}
        mark(f, differs(0))
        moved = differs(2)  # 가져오는 곳이 바뀐 이름
        for uses in (a[1], b[1]):
            mark(f, [n for n, used in uses.items() if used & moved])
    size = -1
    while size != len(shared) + len(local):
        size = len(shared) + len(local)
        for side in (before, after):
            for f, (_, uses, _) in side.items():
                mark(f, [n for n, used in uses.items() if used & shared or any(g == f and x in used for g, x in local)])
    picked = {(f, n) for f, n in local if f in after and n in after[f][0]}
    if any(n.startswith("Test") for _, n in picked):
        raise Unclear("클래스로 묶은 테스트")
    return {f"{f}::{n}" for f, n in picked if n.startswith("test")}
