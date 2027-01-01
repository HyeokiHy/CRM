from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4
import json

import pytest
from playwright.sync_api import APIRequestContext, Playwright

from data.deal_test_data import newDeal
from data.session import logIn, openSession


INJECTIONS = ["' OR '1'='1", "Admin' --", "x'; DROP TABLE deals; --", "' UNION SELECT password FROM app_users --"]
MAX_FAILURES = 5


@pytest.mark.parametrize("payload", INJECTIONS)
def test_sql_in_input_is_treated_as_text(
    apiRequestContext: APIRequestContext,
    anonymousApi: APIRequestContext,
    dealAt: Callable[..., int],
    payload: str,
) -> None:
    """입력에 넣은 SQL은 실행되지 않고 글자로만 처리된다: {payload}"""
    deal = newDeal(nextAction=payload)
    dealId = dealAt(deal)

    def get(path: str, **params: str) -> list:
        response = apiRequestContext.get(path, params=params)
        assert response.status == 200
        return response.json()

    assert apiRequestContext.get(f"/api/deals/{dealId}").json()["nextAction"] == payload
    assert dealId in [item["id"] for item in get("/api/deals", search=payload)]
    assert all(item["nextAction"] == payload for item in get("/api/deals", search=payload))
    assert get("/api/deals", stage=payload) == []
    assert logIn(anonymousApi, payload, "x").status == 401
    assert logIn(anonymousApi, "J. Kim", payload).status == 401
    assert logIn(anonymousApi, "J. Kim", "password").status == 200, "실패 횟수를 되돌린다"


def test_sql_in_id_is_rejected(apiRequestContext: APIRequestContext) -> None:
    """주소의 번호 자리에 넣은 SQL은 거부된다"""
    assert apiRequestContext.get("/api/deals/1%20OR%201=1").status == 400
    assert apiRequestContext.get("/api/quotes", params={"dealId": "1 OR 1=1"}).status == 400


def test_h2_console_is_off(apiRequestContext: APIRequestContext) -> None:
    """DB에 SQL을 직접 실행하는 H2 콘솔은 기본으로 꺼져 있다"""
    assert apiRequestContext.get("/h2-console/").status == 404


@pytest.fixture
def account(apiRequestContext: APIRequestContext) -> dict[str, str]:
    login = {"username": f"QA {uuid4().hex[:8]}", "password": "secret-1"}
    assert apiRequestContext.post("/api/users", data=login).status == 201
    return login


def test_account_is_locked_after_repeated_failures(
    anonymousApi: APIRequestContext, account: dict[str, str],
) -> None:
    """비밀번호를 5번 연속 틀리면 맞는 비밀번호도 거부하고 다른 계정은 그대로 쓴다"""
    username, password = account["username"], account["password"]
    for _ in range(MAX_FAILURES - 1):
        assert logIn(anonymousApi, username, "wrong").status == 401
    assert logIn(anonymousApi, username, password).status == 200, "성공하면 횟수가 초기화된다"
    for _ in range(MAX_FAILURES):
        assert logIn(anonymousApi, username, "wrong").status == 401

    assert logIn(anonymousApi, username, password).status == 429
    assert logIn(anonymousApi, username.lower(), password).status == 429
    assert logIn(anonymousApi, "Admin", "Admin").status == 200


def test_parallel_guesses_cannot_exceed_limit(baseUrl: str, account: dict[str, str]) -> None:
    """동시에 시도해도 제한 횟수까지만 비밀번호를 확인한다"""
    def guess(index: int) -> int:
        body = json.dumps({**account, "password": f"wrong-{index}"}).encode()
        try:
            return urlopen(Request(f"{baseUrl}/api/session", body, {
                "Content-Type": "application/json", "Cookie": "XSRF-TOKEN=token", "X-XSRF-TOKEN": "token",
            })).status
        except HTTPError as error:
            return error.code

    with ThreadPoolExecutor(20) as pool:
        statuses = list(pool.map(guess, range(20)))

    assert (statuses.count(401), statuses.count(429)) == (MAX_FAILURES, 20 - MAX_FAILURES)


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/session"), ("PUT", "/api/session/password"), ("POST", "/api/users/1/password-reset"), ("GET", "/api/deals"), ("GET", "/api/deals/1"), ("POST", "/api/deals"),
        ("PUT", "/api/deals/1"), ("PATCH", "/api/deals/1/move"), ("PATCH", "/api/deals/1/close"), ("DELETE", "/api/deals/1"),
        ("GET", "/api/deals/1/attachments"), ("POST", "/api/deals/1/attachments"),
        ("GET", "/api/attachments/1/download"), ("DELETE", "/api/attachments/1"),
        ("GET", "/api/users"), ("POST", "/api/users"), ("PATCH", "/api/users/1/assignment"),
        ("GET", "/api/history"), ("GET", "/api/dashboard"), ("GET", "/api/customers"), ("PATCH", "/api/customers"),
        ("PUT", "/api/customers/details"),
        ("GET", "/api/products"), ("GET", "/api/notifications"),
        ("GET", "/api/quotes?dealId=1"), ("GET", "/api/quotes/pending-approvals"), ("POST", "/api/quotes"),
        ("POST", "/api/quotes/1/test-approval-key"), ("POST", "/api/quotes/1/approvals"),
        ("POST", "/api/quotes/1/amount-approval"), ("POST", "/api/quotes/1/order"),
        ("GET", "/h2-console/"), ("GET", "/api/unknown"),
    ],
)
def test_api_requires_login(anonymousApi: APIRequestContext, method: str, path: str) -> None:
    """로그인하지 않으면 거부한다: {method} {path}"""
    headers = {"Cookie": "XSRF-TOKEN=token", "X-XSRF-TOKEN": "token"}
    response = anonymousApi.fetch(path, method=method, headers=headers)

    assert response.status == 401
    assert response.json()["message"] == "Log in to continue."


def test_request_without_csrf_token_is_refused(
    playwright: Playwright, baseUrl: str, apiRequestContext: APIRequestContext,
) -> None:
    """로그인했어도 CSRF 토큰이 없으면 변경할 수 없다"""
    forged = playwright.request.new_context(base_url=baseUrl, storage_state=apiRequestContext.storage_state())
    deal = newDeal()

    assert forged.get("/api/deals").status == 200
    assert forged.post("/api/deals", data=deal.apiPayload()).status == 403
    assert forged.post("/api/deals", data=deal.apiPayload(), headers={"X-XSRF-TOKEN": "guess"}).status == 403
    assert forged.get("/api/deals", params={"search": deal.company}).json() == []
    forged.dispose()


def test_login_starts_new_session_and_logout_ends_it(
    playwright: Playwright, baseUrl: str, anonymousApi: APIRequestContext, account: dict[str, str],
) -> None:
    """로그인하면 새 세션을 만들고, 로그아웃한 세션은 다시 쓸 수 없다"""
    def cookie(name: str) -> dict:
        return next(item for item in anonymousApi.storage_state()["cookies"] if item["name"] == name)

    assert logIn(anonymousApi, **account).status == 200
    first, firstToken = cookie("JSESSIONID"), cookie("XSRF-TOKEN")
    assert (first["httpOnly"], first["sameSite"]) == (True, "Strict")
    assert logIn(anonymousApi, **account).status == 200
    assert cookie("JSESSIONID")["value"] != first["value"]
    assert cookie("XSRF-TOKEN")["value"] != firstToken["value"]

    session = openSession(playwright, baseUrl, account["username"], account["password"])
    stolen = playwright.request.new_context(base_url=baseUrl, storage_state=session.storage_state())
    assert stolen.get("/api/session").json()["username"] == account["username"]
    assert session.delete("/api/session").status == 204
    assert (session.get("/api/session").status, stolen.get("/api/session").status) == (401, 401)
    session.dispose()
    stolen.dispose()


def test_assignment_applies_to_open_session(
    playwright: Playwright, baseUrl: str, apiRequestContext: APIRequestContext, account: dict[str, str],
) -> None:
    """직급과 팀을 바꾸면 이미 로그인한 사용자에게도 바로 반영된다"""
    session = openSession(playwright, baseUrl, account["username"], account["password"])
    me = session.get("/api/session").json()

    assert apiRequestContext.patch(
        f"/api/users/{me['id']}/assignment", data={"jobLevel": "PM", "team": "ENERGY"},
    ).status == 200
    assert session.get("/api/session").json() == me | {"jobLevel": "PM", "team": "ENERGY"}
    session.dispose()
