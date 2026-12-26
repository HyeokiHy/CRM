from collections.abc import Callable
from uuid import uuid4

import pytest
from playwright.sync_api import APIRequestContext, APIResponse

from data.deal_api import moveDeal
from data.deal_test_data import newDeal


def createUser(api: APIRequestContext, username: str, password: str, **extra: str) -> APIResponse:
    return api.post("/api/users", data={"username": username, "password": password, **extra})


def moveNewDeal(
    api: APIRequestContext, dealAt: Callable[..., int], stage: str, username: str, password: str,
) -> APIResponse:
    return moveDeal(
        api, dealAt(newDeal(), stage), "next", {"username": username, "password": password},
    )


def test_created_user_can_sign_in_without_admin_rights(
    apiRequestContext: APIRequestContext, dealAt: Callable[..., int],
) -> None:
    """생성한 사용자는 로그인할 수 있지만 관리자 권한은 없다"""
    username = f"QA {uuid4().hex[:8]}"

    created = createUser(apiRequestContext, f"  {username} ", "secret-1", role="ADMIN", jobLevel="C_LEVEL", team="ENERGY")

    assert created.status == 201
    body = created.json()
    assert body == {"id": body["id"], "username": username, "role": "USER", "jobLevel": "SALES", "team": None}
    assert created.headers["location"] == f"/api/users/{body['id']}"
    assert moveNewDeal(apiRequestContext, dealAt, "REGISTRATION", username, "secret-1").status == 200
    assert moveNewDeal(apiRequestContext, dealAt, "GO_NO_GO", username, "secret-1").status == 403


def test_duplicate_username_is_rejected_and_keeps_original_password(
    apiRequestContext: APIRequestContext, dealAt: Callable[..., int],
) -> None:
    """대소문자나 공백만 다른 사용자명은 거부하고 기존 비밀번호를 유지한다"""
    username = f"QA {uuid4().hex[:8]}"
    assert createUser(apiRequestContext, username, "original").status == 201

    duplicate = createUser(apiRequestContext, f" {username.lower()} ", "replaced")

    assert duplicate.status == 409
    assert duplicate.json()["message"] == "Username already exists."
    assert moveNewDeal(apiRequestContext, dealAt, "REGISTRATION", username, "original").status == 200
    assert moveNewDeal(apiRequestContext, dealAt, "REGISTRATION", username, "replaced").status == 401


@pytest.mark.parametrize(
    ("case", "username", "password", "field"),
    [
        ("빈 사용자명", "  ", "secret-1", "username"),
        ("61자 사용자명", "u" * 61, "secret-1", "username"),
        ("빈 비밀번호", "QA blank password", " ", "password"),
        ("121자 비밀번호", "QA long password", "p" * 121, "password"),
    ],
    ids=["blank-username", "long-username", "blank-password", "long-password"],
)
def test_user_creation_rejects_invalid_input(
    apiRequestContext: APIRequestContext, case: str, username: str, password: str, field: str,
) -> None:
    """잘못된 입력으로 사용자를 만들 수 없다: {case}"""
    rejected = createUser(apiRequestContext, username, password)

    assert rejected.status == 400
    assert list(rejected.json()["fieldErrors"]) == [field]
