from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4
import json

import pytest
from playwright.sync_api import APIRequestContext

from data.deal_api import ADMIN
from data.deal_test_data import newDeal


INJECTIONS = ["' OR '1'='1", "Admin' --", "x'; DROP TABLE deals; --", "' UNION SELECT password FROM app_users --"]
MAX_FAILURES = 5


@pytest.mark.parametrize("payload", INJECTIONS)
def test_sql_in_input_is_treated_as_text(
    apiRequestContext: APIRequestContext, dealAt: Callable[..., int], payload: str,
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
    assert get("/api/notifications", recipient=payload) == []
    assert get("/api/quotes/pending-approvals", approver=payload) == []
    for login in ({"username": payload, "password": "x"}, {"username": "J. Kim", "password": payload}):
        assert apiRequestContext.post("/api/users/list", data=login).status == 401
    # J. Kim의 실패 횟수를 되돌린다.
    assert apiRequestContext.post(
        "/api/users/list", data={"username": "J. Kim", "password": "password"},
    ).status == 403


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
    apiRequestContext: APIRequestContext, account: dict[str, str],
) -> None:
    """비밀번호를 5번 연속 틀리면 맞는 비밀번호도 거부하고 다른 계정은 그대로 쓴다"""
    def login(**change: str) -> int:
        # 로그인에 성공하면 일반 사용자라 403이 나온다.
        return apiRequestContext.post("/api/users/list", data={**account, **change}).status

    for _ in range(MAX_FAILURES - 1):
        assert login(password="wrong") == 401
    assert login() == 403, "성공하면 횟수가 초기화된다"
    for _ in range(MAX_FAILURES):
        assert login(password="wrong") == 401

    assert login() == 429
    assert login(username=account["username"].lower()) == 429
    assert apiRequestContext.post("/api/users/list", data=ADMIN).status == 200


def test_parallel_guesses_cannot_exceed_limit(baseUrl: str, account: dict[str, str]) -> None:
    """동시에 시도해도 제한 횟수까지만 비밀번호를 확인한다"""
    def guess(index: int) -> int:
        body = json.dumps({**account, "password": f"wrong-{index}"}).encode()
        try:
            return urlopen(Request(
                f"{baseUrl}/api/users/list", body, {"Content-Type": "application/json"},
            )).status
        except HTTPError as error:
            return error.code

    with ThreadPoolExecutor(20) as pool:
        statuses = list(pool.map(guess, range(20)))

    assert (statuses.count(401), statuses.count(429)) == (MAX_FAILURES, 20 - MAX_FAILURES)
