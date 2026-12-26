from collections.abc import Callable

from playwright.sync_api import APIRequestContext, Page, expect

from data.deal_test_data import newDeal
from data.quote_api import createQuote, placeOrder, waitForNotifications
from pages.crm_board_page import CrmBoardPage


def test_deal_owner_sees_order_notification(
    page: Page,
    apiRequestContext: APIRequestContext,
    apiAs: Callable[[str], APIRequestContext],
    crmBoardPage: CrmBoardPage,
) -> None:
    """담당자가 알림 화면에서 주문 알림을 본다"""
    deal = newDeal(owner="S. Lee")
    quoteId = createQuote(apiRequestContext, deal, "PKG-100", 50)["id"]
    assert placeOrder(apiRequestContext, quoteId).status == 200
    waitForNotifications(apiAs("S. Lee"), deal)

    crmBoardPage.signInAs("S. Lee")
    crmBoardPage.notificationsButton().click()

    message = page.get_by_role("dialog").get_by_text(deal.company)
    expect(message).to_have_count(1)
    expect(message).to_contain_text("$5,500")
