from collections.abc import Callable
from uuid import uuid4

import pytest
from playwright.sync_api import APIRequestContext, APIResponse, Playwright

from data.session import csrfToken, logIn, openSession


INITIAL = "initial-1"
CHANGED = "changed-1"


@pytest.fixture
def username(apiRequestContext: APIRequestContext) -> str:
    name = f"QA {uuid4().hex[:8]}"
    created = apiRequestContext.post("/api/users", data={"username": name, "password": INITIAL})
    assert created.status == 201
    return name


def changePassword(api: APIRequestContext, current: str, new: str) -> APIResponse:
    return api.put(
        "/api/session/password", data={"currentPassword": current, "newPassword": new},
        headers={"X-XSRF-TOKEN": csrfToken(api)},
    )


def userId(admin: APIRequestContext, username: str) -> int:
    return next(item["id"] for item in admin.get("/api/users").json() if item["username"] == username)


def resetPassword(api: APIRequestContext, targetId: int) -> APIResponse:
    return api.post(f"/api/users/{targetId}/password-reset")


def test_new_user_must_change_password_first(anonymousApi: APIRequestContext, username: str) -> None:
    """새 사용자는 비밀번호를 바꾸기 전에는 다른 기능을 쓸 수 없다"""
    api = anonymousApi
    assert logIn(api, username, INITIAL).json()["passwordChangeRequired"] is True

    for path in ("/api/deals", "/api/products", "/api/notifications", "/api/quotes?dealId=1"):
        blocked = api.get(path)
        assert (blocked.status, blocked.json()["message"]) == (403, "Change your password to continue.")
    assert api.get("/api/session").status == 200

    changed = changePassword(api, INITIAL, CHANGED)

    assert (changed.status, changed.json()["passwordChangeRequired"]) == (200, False)
    assert api.get("/api/deals").status == 200
    assert logIn(api, username, INITIAL).status == 401
    assert logIn(api, username, CHANGED).json()["passwordChangeRequired"] is False


@pytest.mark.parametrize(
    ("case", "current", "new"),
    [
        ("현재 비밀번호가 틀림", "wrong-password", CHANGED),
        ("현재와 같은 비밀번호", INITIAL, INITIAL),
        ("7자 비밀번호", INITIAL, "short-1"),
        ("121자 비밀번호", INITIAL, "p" * 121),
        ("공백만 있는 비밀번호", INITIAL, " " * 8),
    ],
    ids=["wrong-current", "same", "short", "long", "blank"],
)
def test_invalid_password_change_is_rejected(
    anonymousApi: APIRequestContext, username: str, case: str, current: str, new: str,
) -> None:
    """비밀번호를 바꿀 수 없다: {case}"""
    assert logIn(anonymousApi, username, INITIAL).status == 200

    assert changePassword(anonymousApi, current, new).status == 400

    assert logIn(anonymousApi, username, INITIAL).status == 200


def test_wrong_current_password_counts_as_login_failure(anonymousApi: APIRequestContext, username: str) -> None:
    """로그인된 화면에서도 현재 비밀번호를 5번 넘게 추측할 수 없다"""
    assert logIn(anonymousApi, username, INITIAL).status == 200

    statuses = [changePassword(anonymousApi, "wrong-password", CHANGED).status for _ in range(5)]

    assert statuses == [400] * 5
    assert changePassword(anonymousApi, INITIAL, CHANGED).status == 429


def test_password_change_ends_other_sessions(
    playwright: Playwright, baseUrl: str, anonymousApi: APIRequestContext, username: str,
) -> None:
    """비밀번호를 바꾸면 다른 곳의 로그인은 끝나고 바꾼 곳은 유지된다"""
    other = openSession(playwright, baseUrl, username, INITIAL)
    assert logIn(anonymousApi, username, INITIAL).status == 200

    assert changePassword(anonymousApi, INITIAL, CHANGED).status == 200

    assert other.get("/api/session").status == 401
    assert anonymousApi.get("/api/session").status == 200
    other.dispose()


def test_admin_reset_issues_temporary_password_and_unlocks(
    playwright: Playwright,
    baseUrl: str,
    apiRequestContext: APIRequestContext,
    anonymousApi: APIRequestContext,
    username: str,
) -> None:
    """관리자가 초기화하면 기존 로그인과 비밀번호가 끊기고, 잠긴 계정도 임시 비밀번호로 로그인할 수 있다"""
    session = openSession(playwright, baseUrl, username, INITIAL)
    for _ in range(5):
        logIn(anonymousApi, username, "wrong-password")
    assert logIn(anonymousApi, username, INITIAL).status == 429

    reset = resetPassword(apiRequestContext, userId(apiRequestContext, username))

    assert reset.status == 200
    temporary = reset.json()["temporaryPassword"]
    assert len(temporary) == 12
    assert session.get("/api/session").status == 401
    assert logIn(anonymousApi, username, INITIAL).status == 401
    assert logIn(anonymousApi, username, temporary).json()["passwordChangeRequired"] is True
    session.dispose()


def test_only_admin_can_reset_password_of_others(
    apiRequestContext: APIRequestContext, apiAs: Callable[[str], APIRequestContext], username: str,
) -> None:
    """관리자만 다른 사람의 비밀번호를 초기화할 수 있고, 자기 것은 초기화할 수 없다"""
    assert resetPassword(apiAs("C. Park"), userId(apiRequestContext, username)).status == 403
    assert resetPassword(apiRequestContext, 999999).status == 404
    assert resetPassword(apiRequestContext, userId(apiRequestContext, "Admin")).status == 400
