"""pytest 플러그인: 테스트마다 실행된 줄을 따로 저장한다."""
import inspect, json, os, re, socket
from pathlib import Path
import pytest

OUT = os.environ.get("IMPACTMAP_OUT")
PORT = int(os.environ.get("IMPACTMAP_AGENT_PORT", "0"))


class Browser:
    """Playwright 기본 브라우저 대신 IMPACTMAP_CHROMIUM의 실행 파일을 쓴다."""

    @pytest.fixture(scope="session")
    def browser_type_launch_args(self, browser_type_launch_args):
        return {**browser_type_launch_args, "executable_path": os.environ["IMPACTMAP_CHROMIUM"]}


def dump() -> bytes:
    """지난 호출 이후 실행된 줄을 받고 초기화한다 (java/LineAgent.java)."""
    with socket.create_connection(("127.0.0.1", PORT), timeout=20) as s:
        data = s.makefile("rb").read()
    if error := json.loads(data).get("error"):
        raise RuntimeError(error)
    return data


def title(item) -> str:
    """지도와 PR 댓글에 보여줄 이름: docstring의 첫 줄. {이름}은 parametrize 값으로 바꾼다."""
    lines = inspect.cleandoc(getattr(item.function, "__doc__", None) or "").splitlines()
    if not lines:
        return ""
    params = {k: v for k, v in getattr(getattr(item, "callspec", None), "params", {}).items() if k != "browser_name"}
    used = set(re.findall(r"\{(\w+)\}", lines[0])) & params.keys()
    name = re.sub(r"\{(\w+)\}", lambda m: text(params[m[1]]) if m[1] in used else m[0], lines[0])
    if params and not used:  # 값이 이름에 없으면 어느 경우인지 구분할 수 있게 붙인다
        name += f" [{', '.join(map(text, params.values()))}]"
    return name


def text(value) -> str:
    return ", ".join(map(str, value)) if isinstance(value, (tuple, list)) else str(value)


def pytest_collection_modifyitems(items):
    for item in items:  # junit.xml을 거쳐 PR 댓글에 쓰인다
        if name := title(item):
            item.user_properties.append(("title", name))


class Recorder:
    def __init__(self):
        self.tests = []

    def pytest_sessionstart(self):
        Path(OUT, "startup.json").write_bytes(dump())

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_protocol(self, item):
        dump()
        yield
        n = len(self.tests)
        Path(OUT, f"t{n}.json").write_bytes(dump())
        self.tests.append({"id": item.nodeid, "title": title(item), "browser": "page" in item.fixturenames})

    def pytest_sessionfinish(self):
        Path(OUT, "tests.json").write_text(json.dumps(self.tests), "utf-8")


def pytest_configure(config):
    if os.environ.get("IMPACTMAP_CHROMIUM"):  # pytest-playwright 뒤에 등록해야 우선한다
        config.pluginmanager.register(Browser())
    if OUT and PORT:
        config.pluginmanager.register(Recorder())
