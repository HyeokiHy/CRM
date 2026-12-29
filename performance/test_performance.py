"""거래가 수천 건일 때의 성능 테스트.

속도와 함께 요청 하나가 실행하는 SQL 수를 확인한다. 속도는 실행하는 컴퓨터에 따라 달라지지만 SQL 수는 늘 같으므로,
데이터가 늘수록 SQL도 늘어나는 문제를 느려지기 전에 찾을 수 있다.

PostgreSQL과 psql, 빌드한 앱이 필요하다. 접속 정보는 PGHOST, PGPORT, PGUSER, PGPASSWORD로 정한다.
crm_performance DB를 새로 만들고 끝나면 지운다.

실행: mvn package -DskipTests && python3 -m pytest performance
"""
import os
import socket
import statistics
import subprocess
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from playwright.sync_api import APIRequestContext, Page, Playwright

from data.session import openSession
from pages.crm_board_page import CrmBoardPage


HERE = Path(__file__).parent
TARGET = HERE.parent / "target"
ENV = {"PGHOST": "localhost", "PGPORT": "5432", "PGUSER": "postgres", "PGCLIENTENCODING": "UTF8", **os.environ}
DB = "crm_performance"

FEW, MANY = 200, 5000  # 영업기회 수
MAX_API_MS = 500  # 1초 안에 화면이 바뀌도록 절반을 서버에 쓴다.
MAX_BOARD_MS = 10_000  # 목표가 아니라, 지금보다 크게 느려지는 것을 막는 값이다.
MAX_SQL = 20
WARM_UP, SAMPLES = 10, 20

NEW_DEAL = {
    "company": "Company 7", "contact": "Performance", "owner": "Y. Jung", "stage": "REGISTRATION", "value": 1000,
    "probability": 10, "priority": "LOW", "closeDate": "2027-01-01", "nextAction": "Call",
}


@dataclass(frozen=True)
class Case:
    name: str
    user: str
    path: str
    rows: int  # 거래가 MANY건일 때 적어도 이만큼은 돌려줘야 한다. 빈 응답이 빠르다고 통과하지 않게 한다.
    body: dict | None = None

    def __str__(self) -> str:
        return f"{self.user} {'POST' if self.body else 'GET'} {self.path}"

    def send(self, api: APIRequestContext) -> list:
        response = api.post(self.path, data=self.body) if self.body else api.get(self.path)
        assert response.ok, response.text()
        result = response.json()
        if self.path.startswith("/api/history"):
            return result["items"]
        return result if isinstance(result, list) else [result]


CASES = [
    Case("영업기회 목록, 관리자", "Admin", "/api/deals", MANY),
    Case("영업기회 목록, 영업사원", "Y. Jung", "/api/deals", MANY),
    Case("영업기회 검색", "Y. Jung", "/api/deals?search=Contact%201", 200),
    Case("고객사 목록, PM", "D. Yoon", "/api/customers", MANY // 10),
    Case("고객사 목록, 영업사원", "Y. Jung", "/api/customers", MANY // 20),
    Case("전체 이력, 관리자", "Admin", "/api/history", 50),
    Case("전체 이력, PM", "D. Yoon", "/api/history", 50),
    Case("전체 이력, 영업사원", "Y. Jung", "/api/history", 50),
    Case("승인 요청, PM", "D. Yoon", "/api/quotes/pending-approvals", MANY // 10),
    Case("승인 요청, 제품군 팀", "Y. Jung", "/api/quotes/pending-approvals", MANY // 10),
    Case("실적 대시보드, PM", "D. Yoon", "/api/dashboard", 1),
    Case("실적 대시보드, 영업사원", "Y. Jung", "/api/dashboard", 1),
    Case("주문 알림", "Y. Jung", "/api/notifications", 50),
    Case("영업기회 등록", "Y. Jung", "/api/deals", 1, NEW_DEAL),
]


def sql(db: str, *arguments: str) -> None:
    command = ["psql", "-Xq", "-v", "ON_ERROR_STOP=1", "-d", db, *arguments]
    result = subprocess.run(command, env=ENV, text=True, encoding="utf-8", capture_output=True)
    assert result.returncode == 0, result.stderr


def addDeals(first: int, last: int) -> None:
    sql(DB, "-v", f"from={first}", "-v", f"to={last}", "-f", str(HERE / "data.sql"))


@dataclass
class Crm:
    url: str
    log: Path
    apiAs: Callable[[str], APIRequestContext]
    sqlWhenFew: dict[str, int] = field(default_factory=dict)
    results: list[str] = field(default_factory=list)

    def countSql(self, case: Case) -> int:
        """요청 하나를 처리하는 동안 로그에 남은 SQL의 수."""
        api = self.apiAs(case.user)  # 로그인에 쓰는 SQL은 세지 않는다.
        start = self.log.stat().st_size
        case.send(api)
        with self.log.open("rb") as log:
            log.seek(start)
            return log.read().count(b"org.hibernate.SQL")


@pytest.fixture(scope="session")
def crm(playwright: Playwright) -> Iterator[Crm]:
    """거래가 적을 때의 SQL 수를 먼저 재고 MANY건까지 늘린 앱."""
    jar = next(TARGET.glob("b2b-crm-*.jar"), None)
    assert jar, "먼저 mvn package -DskipTests로 앱을 빌드하세요."
    sql("postgres", "-c", f"drop database if exists {DB}")
    sql("postgres", "-c", f"create database {DB}")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = {
        **os.environ, "SPRING_PROFILES_ACTIVE": "postgres", "SERVER_PORT": str(port),
        "DB_URL": f"jdbc:postgresql://{ENV['PGHOST']}:{ENV['PGPORT']}/{DB}",
        "DB_USERNAME": ENV["PGUSER"], "DB_PASSWORD": ENV.get("PGPASSWORD", ""),
    }
    log = TARGET / f"{DB}.log"
    sessions: dict[str, APIRequestContext] = {}
    with log.open("w") as output:
        app = subprocess.Popen(
            ["java", "-jar", jar, "--logging.level.org.hibernate.SQL=DEBUG"],
            env=env, stdout=output, stderr=subprocess.STDOUT)
    try:
        deadline = time.monotonic() + 90
        while "Started B2bCrmApplication" not in log.read_text("utf-8", "replace"):
            assert app.poll() is None and time.monotonic() < deadline, f"앱이 뜨지 않았습니다. 로그: {log}"
            time.sleep(0.25)

        def apiAs(username: str) -> APIRequestContext:
            if username not in sessions:
                sessions[username] = openSession(playwright, f"http://localhost:{port}", username)
            return sessions[username]

        crm = Crm(f"http://localhost:{port}", log, apiAs)
        addDeals(1, FEW)
        crm.sqlWhenFew = {case.name: crm.countSql(case) for case in CASES}
        addDeals(FEW + 1, MANY)
        yield crm
        (TARGET / "performance.md").write_text("\n".join([
            f"## 거래 {MANY:,}건일 때의 속도", "",
            f"| 항목 | 중앙값 | 가장 느릴 때 | SQL 수 ({FEW}건 → {MANY:,}건) |", "| --- | ---: | ---: | ---: |",
            *crm.results, ""]), "utf-8")
    finally:
        for session in sessions.values():
            session.dispose()
        app.terminate()
        app.wait(20)
        sql("postgres", "-c", f"drop database if exists {DB} with (force)")


@pytest.mark.parametrize("case", CASES, ids=str)
def test_api_stays_fast_with_thousands_of_deals(crm: Crm, case: Case) -> None:
    """거래가 수천 건이어도 SQL 수가 그대로이고 0.5초 안에 응답한다"""
    count, few = crm.countSql(case), crm.sqlWhenFew[case.name]
    result = f"| {case.name} | {{}} | {{}} | {few} → {count} |"
    if not 0 < count <= MAX_SQL or count != few:
        crm.results.append(result.format("-", "-"))
        pytest.fail(f"요청 하나가 거래 {FEW}건에서 SQL {few}개, {MANY}건에서 {count}개를 실행했다. 두 값이 같고 {MAX_SQL}개 이하여야 한다.")

    api = crm.apiAs(case.user)
    for _ in range(WARM_UP):
        assert len(case.send(api)) >= case.rows
    times = []
    for _ in range(SAMPLES):
        start = time.perf_counter()
        case.send(api)
        times.append((time.perf_counter() - start) * 1000)
    median = statistics.median(times)
    crm.results.append(result.format(f"{median:.0f}ms", f"{max(times):.0f}ms"))

    assert median <= MAX_API_MS, f"중앙값 {median:.0f}ms"


def test_board_opens_with_thousands_of_deals(crm: Crm, page: Page) -> None:
    """거래가 수천 건이어도 보드가 열린다"""
    board = CrmBoardPage(page, crm.url, lambda username: crm.apiAs(username).storage_state()["cookies"])
    board.signInAs("Admin")
    times = []
    for _ in range(5):
        start = time.perf_counter()
        page.goto(crm.url, wait_until="domcontentloaded")
        # expect로 기다리면 Chromium이 큰 응답을 가끔 끝까지 읽지 못해, 페이지 안에서 센다.
        page.wait_for_function("many => document.querySelectorAll('.deal-card').length >= many", arg=MANY)
        # 카드가 화면에 그려질 때까지 기다린다.
        page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
        times.append((time.perf_counter() - start) * 1000)
    median = statistics.median(times)
    crm.results.append(f"| 보드 화면 열기 | {median:.0f}ms | {max(times):.0f}ms | - |")

    assert median <= MAX_BOARD_MS, f"중앙값 {median:.0f}ms"
