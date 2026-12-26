from uuid import uuid4

from playwright.sync_api import APIRequestContext, Page, expect

from data.deal_test_data import newDeal
from data.quote_api import createQuote
from pages.crm_board_page import CrmBoardPage


def test_new_energy_member_gets_pending_approval(
    page: Page, apiRequestContext: APIRequestContext, crmBoardPage: CrmBoardPage,
) -> None:
    """관리자가 화면에서 에너지 팀으로 지정하면 새 팀원의 알림에 승인할 견적이 나타난다"""
    username = f"QA {uuid4().hex[:8]}"
    assert apiRequestContext.post(
        "/api/users", data={"username": username, "password": "password"},
    ).status == 201
    deal = newDeal()
    createQuote(apiRequestContext, deal, "ENE-300", 1)
    badge = page.locator("#pendingApprovalCount")

    page.get_by_role("button", name="Users", exact=True).click()
    row = page.get_by_role("form", name=username)
    expect(row.get_by_label("Level")).to_have_value("SALES")
    row.get_by_label("Team").select_option("ENERGY")
    row.get_by_role("button", name="Save").click()
    expect(row.get_by_role("status")).to_have_text("Saved")
    page.get_by_role("dialog").get_by_role("button", name="Close").click()
    expect(badge).to_be_hidden()

    crmBoardPage.setCurrentUser(username, "password")
    expect(badge).to_be_visible()
    crmBoardPage.notificationsButton().click()
    expect(page.get_by_role("dialog").get_by_role("button", name=deal.company)).to_contain_text(
        "$8,900) needs your approval (Energy products)"
    )


def test_user_management_shows_reason_to_non_admin(page: Page, crmBoardPage: CrmBoardPage) -> None:
    """관리자가 아니면 사용자 관리 화면에 이유가 나온다"""
    crmBoardPage.setCurrentUser("C. Park", "password")

    page.get_by_role("button", name="Users", exact=True).click()

    expect(page.get_by_role("dialog")).to_contain_text("Only an admin can manage users.")
