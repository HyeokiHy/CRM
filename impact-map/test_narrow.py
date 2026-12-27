"""변경 범위를 좁히는 규칙의 테스트. 작은 예제 소스 두 벌을 비교한다. 앱은 필요 없다.

실행: python3 -m pytest impact-map/test_narrow.py
"""
import json, subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

import narrow

GRAPH = Path(__file__).with_name("java") / "Graph.java"
BASE = {
    "Marks.java": "package p; @interface Service {} @interface Entity {} @interface Column { int length() default 0; } @interface Transactional {} "
                  "@interface EventListener {} @interface RestController {} @interface RequestMapping { String value(); } @interface GetMapping { String value() default \"\"; }",
    "Repo.java": "package p; interface Repo { int count(); }",
    "Text.java": "package p; class Text { static String of(Object o) { return \"\" + o; } }",
    "a/Tool.java": "package p.a; public class Tool { public static int one() { return 1; } }",
    "b/Tool.java": "package p.b; public class Tool { public static int one() { return 2; } }",
    "Deals.java": """package p;
import p.a.Tool;
@Service class Deals {
    static final int LIMIT = 5;
    private final Repo repo;
    Deals(Repo repo) { this.repo = repo; }
    int move() { return repo.count(); }
    int size() { return Tool.one() + LIMIT; }
    String show() { return Text.of("x"); }
}""",
    "Deal.java": "package p; @Entity class Deal { @Column(length = 80) String company; int value; int getValue() { return value; } }",
    "Level.java": "package p; enum Level { LOW, HIGH; }",
    "Row.java": "package p; record Row(int a, int b) {}",
    "DealApi.java": "package p; @RestController @RequestMapping(\"/api/deals\") class DealApi { @GetMapping(\"/{id}\") int one() { return 1; } }",
}
NONE = (set(), set())

# 이름: ({파일: [(원래, 바뀐 것)] 또는 새 내용}, 바뀐 메서드, 선언이 바뀐 타입). 기대값 "전체"는 전체 실행
JAVA = {
    "주석과 빈 줄": ({"Deals.java": [("    int move()", "    /** 옮긴다 */\n\n    int move()")]}, *NONE),
    "본문 변경": ({"Deals.java": [("return repo.count();", "return repo.count() + 1;")]}, {"Deals.move()"}, set()),
    "새 메서드와 부르는 코드": ({"Deals.java": [("return repo.count();", "return twice();"), ("    int size", "    private int twice() { return 2; }\n    int size")]}, {"Deals.move()"}, set()),
    "의존성 추가": ({"Deals.java": [("Repo repo;", "Repo repo; private final Level level;"), ("Deals(Repo repo) {", "Deals(Repo repo, Level level) { this.level = level;")]}, *NONE),
    "생성자에 다른 코드": ({"Deals.java": [("Deals(Repo repo) {", "Deals(Repo repo, Level level) { repo.count();")]}, "전체", None),
    "새 상수": ({"Deals.java": [("static final int LIMIT", "static final int MORE = 6; static final int LIMIT")]}, *NONE),
    "상수 값 변경": ({"Deals.java": [("LIMIT = 5", "LIMIT = 6")]}, set(), {"Deals"}),
    "import만 변경": ({"Deals.java": [("import p.a.Tool", "import p.b.Tool")]}, {"Deals.size()"}, set()),
    "오버로딩으로 부르는 대상이 바뀜": ({"Text.java": [("class Text {", "class Text { static String of(String s) { return s; }")]}, {"Deals.show()"}, set()),
    "재정의": ({"Deals.java": [("    int size", "    public String toString() { return \"\"; }\n    int size")]}, set(), {"Deals"}),
    "JSON에 나올 수 있는 getter": ({"Deal.java": [("int getValue", "int getExtra() { return 1; } int getValue")]}, set(), {"Deal"}),
    "엔티티의 새 필드": ({"Deal.java": [("int value;", "int value; int extra;")]}, set(), {"Deal"}),
    "enum 순서": ({"Level.java": [("LOW, HIGH", "HIGH, LOW")]}, set(), {"Level"}),
    "record 항목 순서": ({"Row.java": [("int a, int b", "int b, int a")]}, set(), {"Row"}),
    "새 메서드가 이벤트를 받음": ({"Deals.java": [("    int size", "    @EventListener void on(String s) {}\n    int size")]}, "전체", None),
    "기존 주소에 새 API": ({"DealApi.java": [("@GetMapping(\"/{id}\")", "@GetMapping(\"/new\") int two() { return 2; } @GetMapping(\"/{id}\")")]}, {"DealApi.one()"}, {"DealApi"}),
    "메서드 삭제": ({"Text.java": [("static String of(Object o) { return \"\" + o; }", "")], "Deals.java": [("Text.of(\"x\")", "\"x\"")]}, {"Text.of()", "Deals.show()"}, set()),
    "새 서비스": ({"Notes.java": "package p; @Service class Notes { private final Repo repo; Notes(Repo repo) { this.repo = repo; } int all() { return repo.count(); } }"}, *NONE),
    "새 API": ({"NoteApi.java": "package p; @RestController @RequestMapping(\"/api/notes\") class NoteApi { @GetMapping int all() { return 1; } }"}, *NONE),
    "새 서비스가 시작할 때 실행됨": ({"Notes.java": "package p; @Service class Notes { Notes(Repo repo) { repo.count(); } }"}, "전체", None),
    "새 파일이 다른 타입을 구현": ({"Fake.java": "package p; class Fake implements Repo { public int count() { return 0; } }"}, "전체", None),
    "모르는 애너테이션이 붙은 새 파일": ({"Other.java": "package p; @Marker class Other {} @interface Marker {}"}, "전체", None),
    "기존 주소와 겹치는 새 파일": ({"FileApi.java": "package p; @RestController @RequestMapping(\"/api/deals/files\") class FileApi { @GetMapping int all() { return 1; } }"}, "전체", None),
}


def graph(root, files):
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, "utf-8")
    r = subprocess.run(["java", str(GRAPH), str(root), str(root)], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def edited(files, change):
    files = dict(files)
    for name, edit in change.items():
        if isinstance(edit, str):
            files[name] = edit
            continue
        for a, b in edit:
            assert files[name].count(a) == 1, (name, a)
            files[name] = files[name].replace(a, b)
    return files


@pytest.fixture(scope="module")
def graphs(tmp_path_factory):
    versions = {"": BASE, **{name: edited(BASE, case[0]) for name, case in JAVA.items()}}
    with ThreadPoolExecutor(4) as pool:
        jobs = {name: pool.submit(graph, tmp_path_factory.mktemp("src"), files) for name, files in versions.items()}
        return {name: job.result() for name, job in jobs.items()}


@pytest.mark.parametrize("name", JAVA)
def test_java(graphs, name):
    everything, methods, types = narrow.java(graphs[""], graphs[name])
    _, expected, declared = JAVA[name]
    if expected == "전체":
        assert everything
        return
    assert not everything
    assert {narrow.short(m) for m in methods} == expected
    assert {narrow.short(t) for t in types} == declared


TESTS = {
    "t/conftest.py": "import pytest\nfrom pages.board import Board\nfrom data.deal import make\n"
                     "@pytest.fixture\ndef board(page):\n    return Board(page)\n@pytest.fixture\ndef deal():\n    return make()\n",
    "t/pages/board.py": "class Board:\n    def __init__(self, page):\n        self.page = page\n    def open(self):\n        self.go()\n"
                        "    def go(self):\n        pass\n    def alert(self):\n        pass\n",
    "t/data/deal.py": "import json\nSTAGES = ['A', 'B']\nPDF, CSV = 1, 2\ndef make():\n    return STAGES[0]\n",
    "t/test_a.py": "from data.deal import PDF\ndef test_open(board):\n    board.open()\ndef test_alert(board):\n    board.alert()\ndef test_pdf():\n    assert PDF\n",
    "t/test_b.py": "import pytest\ndef helper(x):\n    return x\ndef test_deal(deal):\n    assert deal\ndef test_other():\n    assert helper(1)\n"
                   "@pytest.mark.usefixtures('deal')\ndef test_marked():\n    pass\n",
}
ALL = {"open", "alert", "pdf", "deal", "other", "marked"}
PYTHON = {
    "주석": ({"t/pages/board.py": [("    def go(self):", "    # 이동\n    def go(self):")]}, set()),
    "테스트 하나": ({"t/test_a.py": [("board.alert()", "board.alert() or 1")]}, {"alert"}),
    "테스트 추가": ({"t/test_b.py": [("def test_other", "def test_new():\n    pass\ndef test_other")]}, {"new"}),
    "테스트 삭제": ({"t/test_a.py": [("def test_pdf():\n    assert PDF\n", "")]}, set()),
    "파일 안 도우미": ({"t/test_b.py": [("return x", "return x + 1")]}, {"other"}),
    "다른 메서드를 거쳐 쓰임": ({"t/pages/board.py": [("    def go(self):\n        pass", "    def go(self):\n        return 1")]}, {"open"}),
    "화면 클래스의 생성자": ({"t/pages/board.py": [("self.page = page", "self.page = None")]}, {"open", "alert"}),
    "상수에서 fixture까지": ({"t/data/deal.py": [("['A', 'B']", "['B']")]}, {"deal", "marked"}),
    "함께 정한 상수": ({"t/data/deal.py": [("PDF, CSV = 1, 2", "PDF, CSV = 0, 2")]}, {"pdf"}),
    "쓰지 않는 새 함수": ({"t/data/deal.py": [("def make", "def extra():\n    pass\ndef make")]}, set()),
    "가져오는 곳만 변경": ({"t/conftest.py": [("from data.deal import make", "from data.other import make")], "t/data/other.py": "def make():\n    return 0\n"}, {"deal", "marked"}),
    "자동 fixture": ({"t/conftest.py": [("@pytest.fixture\ndef deal", "@pytest.fixture(autouse=True)\ndef extra():\n    pass\n@pytest.fixture\ndef deal")]}, None),
    "플러그인 fixture 재정의": ({"t/conftest.py": [("@pytest.fixture\ndef deal", "@pytest.fixture\ndef context():\n    pass\n@pytest.fixture\ndef deal")]}, None),
    "pytest hook": ({"t/conftest.py": [("@pytest.fixture\ndef deal", "def pytest_runtest_setup(item):\n    pass\n@pytest.fixture\ndef deal")]}, None),
    "공용 코드가 불러올 때 실행하는 줄": ({"t/data/deal.py": [("import json\n", "import json\njson.x = 1\n")]}, None),
    "해석할 수 없는 코드": ({"t/data/deal.py": [("def make():", "def make(:")]}, None),
}


@pytest.mark.parametrize("name", PYTHON)
def test_python(name):
    change, expected = PYTHON[name]
    new = edited(TESTS, change)
    if expected is None:
        with pytest.raises(narrow.Unclear):
            narrow.python(TESTS, new)
    else:
        assert {t.split("::test_")[1] for t in narrow.python(TESTS, new)} == expected
