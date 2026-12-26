from collections.abc import Callable
from uuid import uuid4

import pytest
from playwright.sync_api import APIRequestContext, APIResponse

from data.session import logIn


def createUser(api: APIRequestContext, username: str, password: str, **extra: str) -> APIResponse:
    return api.post("/api/users", data={"username": username, "password": password, **extra})


def test_created_user_can_log_in_without_admin_rights(
    apiRequestContext: APIRequestContext, anonymousApi: APIRequestContext,
) -> None:
    """생성한 사용자는 로그인할 수 있지만 관리자 권한은 없다"""
    username = f"QA {uuid4().hex[:8]}"

    created = createUser(
        apiRequestContext, f"  {username} ", "secret-1", role="ADMIN", jobLevel="C_LEVEL", team="ENERGY")

    assert created.status == 201
    body = created.json()
    assert body == {
        "id": body["id"], "username": username, "role": "USER", "jobLevel": "SALES", "team": None,
        "passwordChangeRequired": True,
    }
    assert created.headers["location"] == f"/api/users/{body['id']}"
    loggedIn = logIn(anonymousApi, username, "secret-1")
    assert (loggedIn.status, loggedIn.json()) == (200, body)


def test_duplicate_username_is_rejected_and_keeps_original_password(
    apiRequestContext: APIRequestContext, anonymousApi: APIRequestContext,
) -> None:
    """대소문자나 공백만 다른 사용자명은 거부하고 기존 비밀번호를 유지한다"""
    username = f"QA {uuid4().hex[:8]}"
    assert createUser(apiRequestContext, username, "original").status == 201

    duplicate = createUser(apiRequestContext, f" {username.lower()} ", "replaced")

    assert duplicate.status == 409
    assert duplicate.json()["message"] == "Username already exists."
    assert logIn(anonymousApi, username, "replaced").status == 401
    assert logIn(anonymousApi, username, "original").status == 200


@pytest.mark.parametrize(
    ("case", "username", "password", "field"),
    [
        ("빈 사용자명", "  ", "secret-1", "username"),
        ("61자 사용자명", "u" * 61, "secret-1", "username"),
        ("빈 비밀번호", "QA blank password", " ", "password"),
        ("7자 비밀번호", "QA short password", "short-1", "password"),
        ("121자 비밀번호", "QA long password", "p" * 121, "password"),
    ],
    ids=["blank-username", "long-username", "blank-password", "short-password", "long-password"],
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
            f"/api/users/{userId}/assignment", data={"jobLevel": level, "team": team},
        )
        assert response.status == 200
        listed = apiRequestContext.get("/api/users").json()
        assert all("password" not in item for item in listed)
        return next(item for item in listed if item["id"] == userId)

    assigned = {"id": userId, "username": username, "role": "USER", "passwordChangeRequired": True}
    assert assign("TEAM_LEAD", "ENERGY") == assigned | {"jobLevel": "TEAM_LEAD", "team": "ENERGY"}
    assert assign("SALES", None) == assigned | {"jobLevel": "SALES", "team": None}


def test_only_admin_can_manage_users(
    apiRequestContext: APIRequestContext, apiAs: Callable[[str], APIRequestContext],
) -> None:
    """관리자가 아니면 C레벨이라도 사용자를 보거나 만들거나 직급을 바꿀 수 없다"""
    target = next(
        item for item in apiRequestContext.get("/api/users").json() if item["username"] == "C. Park"
    )
    path = f"/api/users/{target['id']}/assignment"
    change = {"jobLevel": "SALES", "team": "ENERGY"}
    api = apiAs("C. Park")

    assert api.get("/api/users").status == 403
    assert createUser(api, f"QA {uuid4().hex[:8]}", "secret-1").status == 403
    assert api.patch(path, data=change).status == 403
    assert apiRequestContext.patch("/api/users/999999/assignment", data=change).status == 404
    assert target in apiRequestContext.get("/api/users").json()
