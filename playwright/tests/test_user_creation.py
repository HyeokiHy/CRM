from uuid import uuid4

from playwright.sync_api import Page

from pages.crm_board_page import CrmBoardPage


def test_user_is_created_from_board_and_duplicate_shows_reason(crmBoardPage: CrmBoardPage) -> None:
    """화면에서 사용자를 만들고, 다시 만들면 이미 있다고 알려준다"""
    username = f"QA {uuid4().hex[:8]}"
    crmBoardPage.setCurrentUser(username, "secret-1")

    assert crmBoardPage.createUser() == f"User {username} was created."
    assert crmBoardPage.createUser() == "Username already exists."


def test_user_creation_without_password_is_not_requested(
    page: Page, crmBoardPage: CrmBoardPage,
) -> None:
    """비밀번호 없이 사용자 생성을 누르면 요청하지 않고 입력을 안내한다"""
    requests = []
    page.on("request", lambda request: requests.append(request.url))
    crmBoardPage.setCurrentUser(f"QA {uuid4().hex[:8]}", "")

    assert crmBoardPage.createUser() == "Enter a username and password before creating a user."
    assert not [url for url in requests if url.endswith("/api/users")]
