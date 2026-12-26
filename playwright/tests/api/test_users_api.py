from collections.abc import Callable
from uuid import uuid4

import pytest
from playwright.sync_api import APIRequestContext, APIResponse

from data.deal_api import ADMIN, moveDeal, user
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


def test_admin_assigns_level_and_team(apiRequestContext: APIRequestContext) -> None:
    """관리자는 직급과 팀을 지정하고 뺄 수 있다"""
    username = f"QA {uuid4().hex[:8]}"
    userId = createUser(apiRequestContext, username, "secret-1").json()["id"]

    def assign(level: str, team: str | None) -> dict:
        response = apiRequestContext.patch(
            f"/api/users/{userId}/assignment", data={"jobLevel": level, "team": team, **ADMIN},
        )
        assert response.status == 200
        listed = apiRequestContext.post("/api/users/list", data=ADMIN).json()
        assert all("password" not in item for item in listed)
        return next(item for item in listed if item["id"] == userId)

    assigned = {"id": userId, "username": username, "role": "USER"}
    assert assign("TEAM_LEAD", "ENERGY") == assigned | {"jobLevel": "TEAM_LEAD", "team": "ENERGY"}
    assert assign("SALES", None) == assigned | {"jobLevel": "SALES", "team": None}


def test_only_admin_can_manage_users(apiRequestContext: APIRequestContext) -> None:
    """관리자가 아니면 C레벨이라도 사용자 목록을 보거나 직급을 바꿀 수 없다"""
    target = next(
        item for item in apiRequestContext.post("/api/users/list", data=ADMIN).json()
        if item["username"] == "C. Park"
    )
    path = f"/api/users/{target['id']}/assignment"
    change = {"jobLevel": "SALES", "team": "ENERGY"}

    for actor, status in ((user("C. Park"), 403), ({"username": "Admin", "password": "wrong"}, 401), ({}, 400)):
        assert apiRequestContext.post("/api/users/list", data=actor).status == status
        assert apiRequestContext.patch(path, data={**change, **actor}).status == status
    assert apiRequestContext.patch("/api/users/999999/assignment", data={**change, **ADMIN}).status == 404
    assert target in apiRequestContext.post("/api/users/list", data=ADMIN).json()
