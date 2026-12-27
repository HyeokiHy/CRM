#!/usr/bin/env python3
"""CRM 연결 지도와 변경 영향 테스트.

  map    소스와 전체 테스트를 분석해 map.json과 map.html을 만든다 (커밋된 소스 기준)
  check  지도 이후의 변경이 어디에 영향을 주는지 보여준다 (map.html에도 표시)
  test   check 후 영향받는 테스트만 실행한다 (--summary 파일: 결과를 Markdown으로 저장)
"""
import argparse, contextlib, hashlib, io, json, os, re, shutil, socket, subprocess, sys, tarfile, tempfile, time, urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import narrow

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CACHE = HERE / ".cache"
MAP = HERE / "map.json"
SRC = "src/main/java/"
TESTS = "playwright/tests/"
MAVEN = "https://repo1.maven.org/maven2/org/ow2/asm/"
ASM = ["asm/9.8/asm-9.8.jar", "asm-tree/9.8/asm-tree-9.8.jar"]


def sh(*cmd, **kw):
    r = subprocess.run([str(c) for c in cmd], cwd=ROOT, text=True, capture_output=True, **kw)
    if r.returncode:
        sys.exit(f"실패: {' '.join(map(str, cmd))[:200]}\n{r.stdout[-3000:]}{r.stderr[-3000:]}")
    return r.stdout


def git(*a):
    return sh("git", "-c", "core.quotepath=off", *a)


# ---------- 빌드와 실행 ----------
def agent():
    """LineAgent를 컴파일해 (에이전트 jar, 필요한 라이브러리 경로)를 돌려준다."""
    CACHE.mkdir(exist_ok=True)
    libs = []
    for path in ASM:
        p = CACHE / Path(path).name
        if not p.exists():
            tmp = p.with_suffix(".part")
            with urllib.request.urlopen(MAVEN + path) as r, tmp.open("wb") as f:
                shutil.copyfileobj(r, f)
            tmp.rename(p)
        libs.append(str(p))
    libs = os.pathsep.join(libs)
    src = HERE / "java/LineAgent.java"
    out = CACHE / f"agent-{hashlib.sha1(src.read_bytes()).hexdigest()[:12]}"
    if not (out / "agent.jar").exists():
        out.mkdir(exist_ok=True)
        sh("javac", "-encoding", "UTF-8", "-cp", libs, "-d", out, src)
        (out / "manifest").write_text("Premain-Class: LineAgent\n")
        sh("jar", "cfm", out / "agent.jar", out / "manifest", "-C", out, "LineAgent.class")
    return out / "agent.jar", libs


def build():
    """앱을 컴파일하고 의존성 클래스패스를 돌려준다."""
    CACHE.mkdir(exist_ok=True)
    cp = CACHE / f"cp-{hashlib.sha1((ROOT / 'pom.xml').read_bytes()).hexdigest()[:12]}.txt"
    if cp.exists():
        sh("mvn", "-q", "-B", "-o", "compile")
    else:
        sh("mvn", "-q", "-B", "compile", "dependency:build-classpath", f"-Dmdep.outputFile={cp}")
    return cp.read_text().strip()


def classpath():
    """의존성 클래스패스. 이미 구해 두었으면 컴파일하지 않는다."""
    cp = CACHE / f"cp-{hashlib.sha1((ROOT / 'pom.xml').read_bytes()).hexdigest()[:12]}.txt"
    return cp.read_text().strip() if cp.exists() else build()


def graph(src, cp):
    return json.loads(sh("java", HERE / "java/Graph.java", src, cp))


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@contextlib.contextmanager
def app(classpath, agent_port=None):
    main = next(p for p in (ROOT / SRC).rglob("*.java") if "@SpringBootApplication" in p.read_text("utf-8"))
    main = str(main.relative_to(ROOT / SRC))[:-5].replace(os.sep, ".")
    port, log = free_port(), CACHE / f"app-{os.getpid()}.log"
    pkg = main.rsplit(".", 1)[0]
    flags = []
    if agent_port:
        jar, libs = agent()
        flags, classpath = [f"-javaagent:{jar}={agent_port},{pkg}"], classpath + os.pathsep + libs
    # 웹 서버는 예시 데이터를 넣는 CommandLineRunner보다 먼저 열린다. 모두 끝났다는 로그를 기다린다.
    ready = "--logging.level.org.springframework.boot.availability=DEBUG"
    with log.open("w") as f:
        p = subprocess.Popen(["java", *flags, "-cp", f"target/classes{os.pathsep}{classpath}", main, f"--server.port={port}", ready],
                             cwd=ROOT, stdout=f, stderr=subprocess.STDOUT)
    url = f"http://localhost:{port}"
    try:
        for _ in range(240):
            if p.poll() is not None or "ACCEPTING_TRAFFIC" in log.read_text("utf-8", "replace"):
                break
            time.sleep(0.25)
        else:
            sys.exit(f"앱이 60초 안에 뜨지 않았습니다. 로그: {log}")
        if p.poll() is not None:
            sys.exit(f"앱이 시작 중 종료되었습니다.\n{log.read_text()[-3000:]}")
        yield url
    finally:
        p.terminate()
        p.wait(20)


def pytest(url, targets, **extra):
    env = {**os.environ, "CRM_BASE_URL": url, "PYTHONPATH": str(HERE), **{k: str(v) for k, v in extra.items()}}
    return subprocess.run([sys.executable, "-m", "pytest", "-p", "impactmap_plugin", *targets], cwd=ROOT, env=env).returncode


# ---------- 지도 만들기 ----------
def at_line(methods, file, line):
    """줄이 속한 메서드."""
    hit = [m for m in methods if m["file"] == file and m["start"] <= line <= m["end"]]
    return min(hit, key=lambda m: m["end"] - m["start"], default=None)


def cmd_map(_):
    dirty = git("status", "--porcelain", "--", "src", "pom.xml", TESTS).strip()
    if dirty:
        sys.exit(f"지도는 커밋된 상태를 기준으로 만듭니다. 먼저 커밋하세요:\n{dirty}")
    cp = build()
    parsed = graph(SRC, cp)
    del parsed["shape"]  # 비교할 때 다시 구한다
    out = CACHE / "runs"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    port = free_port()
    with app(cp, port) as url:
        if pytest(url, [], IMPACTMAP_OUT=out, IMPACTMAP_AGENT_PORT=port):
            sys.exit("테스트가 실패해 지도를 만들지 않았습니다. 실패한 실행 기록은 믿을 수 없습니다.")
    tests = json.loads((out / "tests.json").read_text("utf-8"))
    runs = [json.loads((out / f"t{i}.json").read_text("utf-8")) for i in range(len(tests))]
    startup = json.loads((out / "startup.json").read_text("utf-8"))
    lines = runs[-1]["lines"]

    def methods_of(run):
        """실행된 메서드. record의 생성자처럼 소스에 메서드가 없는 줄은 타입으로 기록한다."""
        found = {(at_line(parsed["methods"], f, n) or at_line(parsed["types"], f, n) or {}).get("id") for f, ns in run.items() for n in ns}
        return sorted(found - {None})

    for i, t in enumerate(tests):
        t["methods"] = methods_of(runs[i]["ran"])
    ran = {(f, n) for r in runs for f, ns in r["ran"].items() for n in ns}
    for m in parsed["methods"]:
        text = (ROOT / SRC / m["file"]).read_text("utf-8").splitlines()
        m["missed"] = [[n, text[n - 1].strip()] for n in lines.get(m["file"], [])
                       if (m["file"], n) not in ran and at_line(parsed["methods"], m["file"], n) is m]
    data = {"commit": git("rev-parse", "HEAD").strip(), **parsed, "tests": tests, "startup": methods_of(startup["ran"])}
    MAP.write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")
    render(data, None)
    print(f"\n지도 완성: 메서드 {len(parsed['methods'])}개, 테스트 {len(tests)}개 → {HERE / 'map.html'}")


# ---------- 변경 영향 ----------
def load():
    if not MAP.exists():
        sys.exit("지도가 없습니다. 먼저 `python3 impact-map/impactmap.py map`을 실행하세요.")
    return json.loads(MAP.read_text("utf-8"))


def changes(commit):
    """{파일: 상태}  지도를 만든 커밋과 지금 작업 폴더의 차이."""
    if subprocess.run(["git", "cat-file", "-e", commit + "^{commit}"], cwd=ROOT, capture_output=True).returncode:
        sys.exit(f"지도를 만든 커밋 {commit[:8]}이 저장소에 없습니다. 지도를 다시 만드세요.")
    res = {}
    for row in git("diff", "--no-renames", "--name-status", commit).splitlines():
        s, f = row.split("\t")
        res[f] = s
    for f in git("ls-files", "--others", "--exclude-standard").splitlines():
        res[f] = "A"
    return res


def files_at(commit, folder, suffix):
    """커밋에 있던 파일 {경로: 내용}. 파일마다 git을 부르면 느려서 한 번에 읽는다."""
    if not git("ls-tree", "--name-only", commit, "--", folder.rstrip("/")).strip():
        return {}
    data = subprocess.run(["git", "archive", commit, folder], cwd=ROOT, capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        return {m.name: tar.extractfile(m).read().decode("utf-8") for m in tar if m.isfile() and m.name.endswith(suffix)}


def java_versions(commit):
    """(지도를 만든 커밋의 소스, 지금 소스)를 같은 JDK로 해석한 결과."""
    cp = classpath()
    with tempfile.TemporaryDirectory() as tmp:
        for f, text in files_at(commit, SRC, ".java").items():
            out = Path(tmp, f)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(text, "utf-8")
        with ThreadPoolExecutor() as pool:
            return tuple(pool.map(lambda src: graph(src, cp), [Path(tmp, SRC), SRC]))


def test_versions(commit):
    """(지도를 만든 커밋, 지금)의 테스트 코드 {파일: 내용}."""
    now = {str(p.relative_to(ROOT)).replace(os.sep, "/"): p.read_text("utf-8") for p in (ROOT / TESTS).rglob("*.py")}
    return files_at(commit, TESTS, ".py"), now


def impact(d):
    methods = {m["id"]: m for m in d["methods"]}
    by_test = {t["id"]: set(t["methods"]) for t in d["tests"]}
    startup = set(d["startup"])
    picked, changed, notes, files, whole = {}, set(), [], [], []

    def pick(ids, why):
        for t in ids:
            picked.setdefault(t, [])
            if why not in picked[t]:
                picked[t].append(why)

    def hitting(ms):
        return [t for t, hit in by_test.items() if hit & ms]

    def everything(why):
        whole.append(why)
        notes.append(f"{why} → 전체 실행")
        pick(by_test, why)

    def nothing(label):
        notes.append(f"{label}: 실행하는 테스트가 없습니다. 직접 확인이 필요합니다.")

    def method_changed(i):
        ms, label = {i}, narrow.short(i)
        if methods[i]["abstract"]:  # 본문이 없어 실행 기록이 없다: 부르는 쪽으로 판단
            ms |= {x for x, to, _ in d["edges"] if to == i}
        changed.add(i)
        if ms & startup:
            return everything(f"{label}: 앱 시작 때 실행되는 코드")
        found = hitting(ms)
        pick(found, label)
        if not found:
            nothing(label)

    def type_changed(t, marks):
        own = {m for m in methods if methods[m]["cls"] == t}
        users = {x for x, to, _ in d["edges"] if to == t or to.startswith(t + "#")}
        users |= {m for u in users if u not in methods for m in methods if methods[m]["cls"] == u}
        label = f"{narrow.short(t)} 클래스 선언부"
        changed.add(t)
        if marks and (own | {t}) & startup:
            return everything(f"{label}: 애너테이션 변경")
        found = hitting(own | users | {t})
        pick(found, label)
        if not found:
            everything(label) if (users - own) & startup else nothing(label)

    java, tests = [], []
    for f, status in sorted(changes(d["commit"]).items()):
        name = f.rsplit("/", 1)[-1]
        if f.startswith("impact-map/") or f.startswith((".github/", "docs/")) or name.endswith(".md") or name in (".gitignore", ".dockerignore", "Dockerfile", "compose.yaml", ".env.example", "LICENSE"):
            if not f.startswith("impact-map/"):
                notes.append(f"{f}: 테스트로 확인되지 않는 파일입니다.")
            continue
        files.append(f)
        if f.startswith("src/main/resources/static/"):
            pick([t["id"] for t in d["tests"] if t["browser"]], f"{name} (화면)")
        elif f.startswith(TESTS) and f.endswith(".py"):
            tests.append(f)
        elif f.startswith(SRC) and f.endswith(".java") and name not in ("package-info.java", "module-info.java"):
            java.append(f)
        else:
            everything(f"{f}: 영향 범위를 좁힐 수 없는 파일")
    if java:
        reasons, ms, types = narrow.java(*java_versions(d["commit"]))
        for why in sorted(set(reasons)):
            everything(why)
        for i in sorted(ms):
            method_changed(i)
        for t, marks in sorted(types.items()):
            type_changed(t, marks)
    if tests:
        old, now = test_versions(d["commit"])
        in_file = lambda t: re.sub(r"\[.*", "", t, flags=re.S)  # 파일::함수[값] → 파일::함수
        try:
            functions = narrow.python(old, now)
        except narrow.Unclear as e:
            everything(str(e))
            functions = {f"{f}::{n}" for f, s in now.items() for n in re.findall(r"^(?:async )?def (test\w*)", s, re.M)}
        # 값이 바뀌면 테스트 이름도 바뀌므로 함수 단위로 실행한다. 없어진 테스트는 뺀다.
        for t in [t for t in picked if in_file(t) in functions or not re.search(rf"^(async )?def {re.escape(in_file(t).split('::')[1])}\(", now.get(t.split("::")[0], ""), re.M)]:
            del picked[t]
        pick(sorted(functions), "테스트 코드 변경")
    return {"files": files, "changed": sorted(changed), "tests": picked, "notes": list(dict.fromkeys(notes)), "whole": bool(whole)}


def cmd_check(_):
    d = load()
    r = impact(d)
    r["procs"] = render(d, r)
    print(f"지도 기준 커밋 {d['commit'][:8]} 이후 변경 파일 {len(r['files'])}개")
    for f in r["files"]:
        print("  -", f)
    print(f"\n실행할 테스트 {len(r['tests'])}개 (지도에 있는 전체 {len(d['tests'])}개)")
    for t, why in r["tests"].items():
        print(f"  ▶ {t.replace(TESTS, '')}\n      이유: {', '.join(why)}")
    for n in r["notes"]:
        print("  !", n)
    return r


def cmd_test(a):
    r = cmd_check(a)
    code, results = 0, {}
    if r["tests"]:
        junit = CACHE / "junit.xml"
        junit.unlink(missing_ok=True)
        with app(build()) as url:
            code = pytest(url, [*([] if r["whole"] else r["tests"]), f"--junitxml={junit}"])
        if junit.exists():
            for c in ET.parse(junit).iter("testcase"):
                name = f"{c.get('classname')}::{c.get('name')}"
                title = next((p.get("value") for p in c.iter("property") if p.get("name") == "title"), "")
                results[name] = (title, c.find("failure") is None and c.find("error") is None)
    else:
        print("\n실행할 테스트가 없습니다.")
    if a.summary:
        Path(a.summary).write_text(summary(load(), r, code, results), "utf-8")
    sys.exit(code)


def summary(d, r, code, results):
    """PR에 보여줄 결과."""
    config = json.loads((HERE / "processes.json").read_text("utf-8"))
    names = {p["id"]: p["name"] for p in config["processes"]}
    clean = lambda s: s.replace("|", "\\|").replace("`", "'").replace("<", "&lt;").replace("@", "@\u200b")
    failed = [(t, title) for t, (title, ok) in results.items() if not ok]
    titles = {t["id"]: t.get("title") for t in d["tests"]}
    label = lambda t, title: f"{clean(title)}<br>`{clean(t)}`" if title else f"`{clean(t)}`"
    picked = len(results) or len(r["tests"])
    if not r["tests"]:
        head = "이 변경과 연결된 테스트가 없습니다"
    elif code:
        head = f"❌ 영향받는 테스트 {picked}개 중 {len(failed)}개 실패" if failed else "❌ 테스트를 실행하지 못했습니다"
    else:
        head = f"✅ 영향받는 테스트 {picked}개 통과"
    out = [f"## {head}", "", f"기준 커밋 `{d['commit'][:8]}`의 테스트 {len(d['tests'])}개 가운데 " + ("이 변경과 연결된 것을 골라 실행했습니다." if r["tests"] else "실행할 것이 없었습니다. 전체 테스트는 따로 실행됩니다.")]
    if failed:
        out += ["", "**실패한 테스트**", *[f"- {label(t, title)}" for t, title in failed[:50]]]
    if r["procs"]:
        out += ["", "**영향받는 업무 프로세스**: " + ", ".join(clean(names[p]) for p in r["procs"])]
    if r["notes"]:
        out += ["", "**확인할 점**", *[f"- {clean(n)}" for n in r["notes"]]]
    if r["tests"]:
        out += ["", "<details><summary>실행한 테스트와 이유</summary>", "", "| 테스트 | 이유 |", "|---|---|"]
        out += [f"| {label(t.replace(TESTS, ''), titles.get(t))} | {clean(', '.join(why))} |" for t, why in list(r["tests"].items())[:100]]
        out += ["", *([f"외 {len(r['tests']) - 100}개", ""] if len(r["tests"]) > 100 else []), "</details>"]
    return "\n".join(out) + "\n"


# ---------- 화면 ----------
def render(d, change):
    config = json.loads((HERE / "processes.json").read_text("utf-8"))
    conf = config["processes"]
    methods = {m["id"]: m for m in d["methods"]}
    types = {t["id"]: t for t in d["types"]}
    out = {}
    for x, y, k in d["edges"]:
        if k in ("call", "inherited", "event"):
            out.setdefault(x, set()).add(y)
    short = lambda i: (lambda c, m: f"{c.rsplit('.', 1)[-1]}.{m.split('(')[0]}")(*i.split("#"))
    by_short = {}
    for i in methods:
        by_short.setdefault(short(i), set()).add(i)
    api = {m["http"]: i for i, m in methods.items() if m["http"]}
    for p in conf:
        missing = [v for v in p.get("via", []) if v not in by_short] + ([] if p["entry"] in api else [p["entry"]])
        if missing:
            print(f"! processes.json의 '{p['name']}'에 적힌 {', '.join(missing)}이 코드에 없습니다.")
    conf = [p for p in conf if p["entry"] in api]
    for r in config["rules"]:
        if r not in by_short:
            print(f"! processes.json의 rules에 적힌 {r}이 코드에 없습니다.")

    service = lambda i: "Service" in {a for a in types[methods[i]["cls"]]["ann"]}
    flow = {y for i in api.values() for y in out.get(i, ()) if y in methods and service(y)}
    marks = {i for v in [*config["rules"], *(v for p in conf for v in p.get("via", []))] for i in by_short.get(v, ())}
    rule = {i for i, m in methods.items() if i not in flow and (i in marks or (service(i) and (m["rejects"] or m["public"]) and m["name"] != "<init>"))}
    base = os.path.commonprefix([t["id"] for t in types.values()]).rsplit(".", 1)[0] + "."
    area = lambda c: c[len(base):].split(".")[0]  # 기본 패키지 바로 아래 패키지를 업무 영역으로 본다
    area_of = lambda i: area(methods[i]["cls"] if i in methods else i.split("#")[0])
    for name in [*config["labels"]]:
        if name not in by_short:
            print(f"! processes.json의 labels에 적힌 {name}이 코드에 없습니다.")
    seen_from_api = set()

    def walk(start, stop=frozenset(), skip=frozenset()):
        seen, todo = set(), [start]
        while todo:
            x = todo.pop()
            for y in out.get(x, ()):
                if y not in seen and y not in skip:
                    seen.add(y)
                    if y not in stop:
                        todo.append(y)
        return seen

    for i in api.values():
        seen_from_api |= walk(i)
    rule &= seen_from_api
    shown = flow | rule
    OPS = [("find", "조회"), ("exists", "조회"), ("count", "조회"), ("save", "저장"), ("delete", "삭제")]
    objects = {i: t for i, t in types.items() if "Entity" in t["ann"]}

    def links(i):
        reach = walk(i, shown)
        objs = {methods[i]["cls"]: set()} if methods[i]["cls"] in objects else {}
        for y in reach - shown:
            c, m = y.split("#")
            if types.get(c, {}).get("entity") in objects:
                objs.setdefault(types[c]["entity"], set()).update(k for p, k in OPS if m.startswith(p))
            elif c in objects:
                objs.setdefault(c, set())
        return sorted(reach & shown), {k: sorted(v) for k, v in objs.items()}, sorted(y for y in reach - shown if y in methods)

    hit = lambda ms, need=any: [n for n, t in enumerate(d["tests"]) if ms and need(m in t["methods"] for m in ms)]
    nodes = []
    for h, i in api.items():
        to, objs, inner = links(i)
        nodes.append({"id": i, "col": "api", "name": h, "to": to, "objs": objs, "inner": inner})
    for i in sorted(shown, key=lambda i: (methods[i]["file"], methods[i]["start"])):
        to, objs, inner = links(i)
        nodes.append({"id": i, "col": "flow" if i in flow else "rule", "name": short(i), "to": to, "objs": objs, "inner": inner, "rejects": methods[i]["rejects"]})
    for n in nodes:
        m = methods[n["id"]]
        parts = [m, *(methods[x] for x in n.pop("inner") if methods[x]["cls"] not in objects)]  # 접어둔 내부 메서드 포함
        n.update(area=area_of(n["id"]), code=short(n["id"]), label=config["labels"].get(short(n["id"]), ""), doc=m["doc"], file=SRC + m["file"], line=m["start"], tests=hit({n["id"]}),
                 events=[y for x, y, k in d["edges"] if k == "event" and x in {p["id"] for p in parts}],
                 missed=[[x["file"].rsplit("/", 1)[-1], line, "" if text == "}" else text]  # "}"만 남으면 끝까지 통과한 적이 없다는 뜻
                         for x in parts for line, text in x["missed"] if text != "}" or x["rejects"]])
    procs = []
    for p in conf:
        own = {i for v in p.get("via", []) for i in by_short.get(v, ())}
        skip = {i for q in conf if q["entry"] == p["entry"] and q is not p for v in q.get("via", []) for i in by_short.get(v, ())} - own
        start = api[p["entry"]]
        ms = walk(start, skip=skip) | {start}
        procs.append({"id": p["id"], "name": p["name"], "area": area_of(start), "api": start, "methods": sorted(ms & (shown | {start})),
                      "all": sorted(ms), "tests": hit(own or {start}, all)})
    if change:
        ch = set(change["changed"])
        cls = {c for c in ch if c in types}
        full = ch | {m for m in methods if methods[m]["cls"] in cls}
        change = {**change, "nodes": sorted(i for i in shown | set(api.values()) if i in full or (walk(i, shown) - shown) & full),
                  "objs": sorted(c for c in objects if c in cls or any(methods[m]["cls"] == c for m in ch & set(methods))),
                  "procs": [p["id"] for p in procs if set(p["all"]) & full]}
    for p in procs:
        del p["all"]
    doc = lambda t: re.sub(r"^test_", "", t.split("::")[1]).replace("[chromium]", "").replace("[chromium-", " [")
    crossing = {}
    for x, y, k in d["edges"]:
        a, b = area_of(x), area_of(y)
        if k in ("call", "inherited", "event") and a != b:
            crossing.setdefault((a, b), set()).add(k == "event")
    used = {n["area"] for n in nodes} | {area(i) for i in objects}
    areas = [{"id": a, "name": config["areas"].get(a, a), "to": [[b, kinds == {True}] for (x, b), kinds in crossing.items() if x == a and b in used]}
             for a in dict.fromkeys([*config["areas"], *sorted(used)]) if a in used]
    remote = subprocess.run(["git", "remote", "get-url", "origin"], cwd=ROOT, capture_output=True, text=True).stdout
    repo = re.search(r"github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?\s*$", remote)
    view = {"commit": d["commit"][:8], "source": f"https://github.com/{repo[1]}/blob/{d['commit']}/" if repo else "", "areas": areas, "procs": procs, "nodes": nodes, "change": change,
            "objs": [{"id": i, "name": i.rsplit(".", 1)[-1], "area": area(i), "doc": t["doc"], "table": t["table"], "file": SRC + t["file"], "line": t["start"]} for i, t in objects.items()],
            "tests": [{"id": t["id"], "name": t.get("title") or doc(t["id"]).replace("_", " "), "code": t["id"].split("::")[1], "kind": "화면" if t["browser"] else "API", "file": t["id"].split("::")[0]} for t in d["tests"]]}
    html = (HERE / "template.html").read_text("utf-8")
    (HERE / "map.html").write_text(html.replace("/*DATA*/null", json.dumps(view, ensure_ascii=False).replace("<", "\\u003c")), "utf-8")
    return change["procs"] if change else []


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    for name, fn in [("map", cmd_map), ("check", cmd_check), ("test", cmd_test)]:
        p = sub.add_parser(name)
        p.set_defaults(fn=fn)
        if name == "test":
            p.add_argument("--summary", metavar="파일")
    args = ap.parse_args()
    args.fn(args)
