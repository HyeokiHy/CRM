from playwright.sync_api import Page, expect

from pages.crm_board_page import CrmBoardPage
from pages.login_form import LoginForm


def test_login_and_logout(page: Page, baseUrl: str) -> None:
    """로그인해야 보드가 보이고, 새로고침해도 유지되며, 로그아웃하면 다시 가려진다"""
    login = LoginForm(page)
    board = page.get_by_role("region", name="Deal pipeline")
    page.goto(baseUrl)
    expect(login.submitButton()).to_be_visible()
    expect(board).to_be_hidden()

    login.logIn("J. Kim", "wrong")
    expect(login.error()).to_have_text("Invalid username or password.")
    expect(board).to_be_hidden()

    login.logIn("J. Kim", "password")
    expect(board).to_contain_text("Atlas Components")
    page.reload()
    expect(page.get_by_role("region", name="Current user")).to_contain_text("J. Kim Sales")
    expect(board).to_contain_text("Atlas Components")

    page.get_by_role("button", name="Log out").click()
    expect(login.submitButton()).to_be_visible()
    expect(board).to_be_hidden()


def test_ended_session_returns_to_login(page: Page, crmBoardPage: CrmBoardPage) -> None:
    """작업 중 세션이 끝나면 화면을 비우고 로그인 화면으로 돌아간다"""
    login = LoginForm(page)
    crmBoardPage.openDeal("Registration", "Atlas Components")
    page.context.clear_cookies(name="JSESSIONID")

    assert crmBoardPage.alertAfter(
        lambda: page.get_by_role("button", name="Save Deal").click()
    ) == "Your session has ended. Log in again."

    expect(page.get_by_role("dialog")).to_be_hidden()
    expect(page.locator(".deal-card")).to_have_count(0)
    expect(login.error()).to_have_text("Your session has ended. Log in again.")
    login.logIn("J. Kim", "password")
    crmBoardPage.expectDealInStage("Registration", "Atlas Components")
