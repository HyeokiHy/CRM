"""pytest 플러그인: 테스트마다 실행된 줄을 따로 저장한다."""
import json, os, socket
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
        self.tests.append({"id": item.nodeid, "browser": "page" in item.fixturenames})

    def pytest_sessionfinish(self):
        Path(OUT, "tests.json").write_text(json.dumps(self.tests), "utf-8")


def pytest_configure(config):
    if os.environ.get("IMPACTMAP_CHROMIUM"):  # pytest-playwright 뒤에 등록해야 우선한다
        config.pluginmanager.register(Browser())
    if OUT and PORT:
        config.pluginmanager.register(Recorder())
