from uuid import uuid4

from playwright.sync_api import APIRequestContext, Page, expect

from data.deal_test_data import newDeal
from data.quote_api import createQuote
from pages.crm_board_page import CrmBoardPage
from pages.login_form import LoginForm
from pages.password_form import PasswordForm


def test_new_energy_member_gets_pending_approval(
    page: Page, apiRequestContext: APIRequestContext, crmBoardPage: CrmBoardPage,
) -> None:
    """관리자가 사용자를 만들어 에너지 팀으로 지정하면 새 팀원의 알림에 승인할 견적이 나타난다"""
    username = f"QA {uuid4().hex[:8]}"
    deal = newDeal()
    quote = createQuote(apiRequestContext, deal, "ENE-300", 1)
    badge = page.locator("#pendingApprovalCount")

    page.get_by_role("button", name="Users", exact=True).click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_label("User", exact=True).fill(username)
    dialog.get_by_label("Initial password").fill("secret-1")
    dialog.get_by_role("button", name="Create User").click()
    expect(dialog.get_by_text(f"User {username} was created.")).to_be_visible()
    row = page.get_by_role("form", name=username)
    expect(row.get_by_label("Level")).to_have_value("SALES")
    row.get_by_label("Team").select_option("ENERGY")
    row.get_by_role("button", name="Save").click()
    expect(row.get_by_role("status")).to_have_text("Saved")
    page.get_by_role("dialog").get_by_role("button", name="Close").click()
    expect(badge).to_be_hidden()

    # 로그아웃하면 다른 테스트도 쓰는 관리자 세션이 끝나므로 쿠키만 지운다.
    page.context.clear_cookies()
    page.reload()
    LoginForm(page).logIn(username, "secret-1")
    PasswordForm(page).change("secret-1", "secret-2")
    expect(crmBoardPage.currentUser()).to_contain_text(f"{username} Sales · Energy team")
    expect(badge).to_be_visible()
    crmBoardPage.notificationsButton().click()
    expect(page.get_by_role("dialog").get_by_role("button", name=f"#{quote['id']} ")).to_have_text(
        f"Hidden customer quote #{quote['id']} ($8,900) needs your approval (Energy products)"
    )


def test_duplicate_user_shows_reason(page: Page, crmBoardPage: CrmBoardPage) -> None:
    """이미 있는 사용자를 만들면 이유가 보인다"""
    page.get_by_role("button", name="Users", exact=True).click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_label("User", exact=True).fill("j. kim")
    dialog.get_by_label("Initial password").fill("secret-1")
    dialog.get_by_role("button", name="Create User").click()

    expect(dialog.get_by_text("Username already exists.")).to_be_visible()


def test_user_management_is_hidden_from_non_admin(page: Page, crmBoardPage: CrmBoardPage) -> None:
    """관리자가 아니면 사용자 관리 버튼이 보이지 않는다"""
    expect(page.get_by_role("button", name="Users", exact=True)).to_be_visible()

    crmBoardPage.signInAs("C. Park")

    expect(page.get_by_role("button", name="Users", exact=True)).to_be_hidden()
