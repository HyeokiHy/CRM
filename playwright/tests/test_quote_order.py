from playwright.sync_api import APIRequestContext, expect

from data.deal_test_data import DealTestData, newDeal
from pages.crm_board_page import CrmBoardPage
from pages.quote_dialog import QuoteDialog


def openQuotes(
    api: APIRequestContext,
    board: CrmBoardPage,
    dialog: QuoteDialog,
    username: str | None = None,
) -> DealTestData:
    deal = newDeal(owner="J. Kim")
    assert api.post("/api/deals", data=deal.apiPayload()).status == 201
    board.open()
    if username:
        board.setCurrentUser(username, "password")
    board.openQuotes("Registration", deal.company)
    dialog.expectReady()
    return deal


def test_quote_without_approval_family_can_be_ordered(
    apiRequestContext: APIRequestContext,
    crmBoardPage: CrmBoardPage,
    quoteDialog: QuoteDialog,
) -> None:
    """승인이 필요 없는 견적은 바로 주문할 수 있다"""
    openQuotes(apiRequestContext, crmBoardPage, quoteDialog)

    quoteDialog.fillLine(0, "Packaging Film Roll (Packaging)", 49)
    expect(quoteDialog.previewTotal()).to_have_text("$5,880")
    quoteDialog.fillLine(0, "Packaging Film Roll (Packaging)", 50)
    expect(quoteDialog.previewTotal()).to_have_text("$5,500")
    quoteDialog.button("Create quote").click()

    expect(quoteDialog.status()).to_have_text("Ready to order")
    expect(quoteDialog.quote().locator("strong")).to_have_text("$5,500")
    quoteDialog.button("Place order").click()

    expect(quoteDialog.status()).to_have_text("Ordered")
    expect(quoteDialog.quote()).to_contain_text("ORD-")
    expect(quoteDialog.button("Place order")).to_have_count(0)


def test_energy_quote_requires_approval_key_before_order(
    apiRequestContext: APIRequestContext,
    crmBoardPage: CrmBoardPage,
    quoteDialog: QuoteDialog,
) -> None:
    """개발환경에서는 테스트 키로 에너지 팀 승인을 대신할 수 있다"""
    openQuotes(apiRequestContext, crmBoardPage, quoteDialog)
    quoteDialog.fillLine(0, "Solar Inverter 10kW (Energy)", 1)
    quoteDialog.button("Create quote").click()

    expect(quoteDialog.status()).to_have_text("Approval required")
    expect(quoteDialog.button("Place order")).to_be_disabled()

    quoteDialog.approvalKey("Energy").fill("ENERGY-guess")
    quoteDialog.button("Approve with key").click()
    expect(quoteDialog.error()).to_have_text("Invalid approval key for ENERGY products.")
    expect(quoteDialog.status()).to_have_text("Approval required")

    quoteDialog.button("Energy product quote approval (test)").click()
    expect(quoteDialog.approvalKey("Energy")).not_to_have_value("ENERGY-guess")
    quoteDialog.button("Approve with key").click()
    expect(quoteDialog.status()).to_have_text("Ready to order")

    quoteDialog.button("Place order").click()
    expect(quoteDialog.status()).to_have_text("Ordered")


def test_large_energy_quote_is_approved_by_team_and_level(
    apiRequestContext: APIRequestContext,
    crmBoardPage: CrmBoardPage,
    quoteDialog: QuoteDialog,
) -> None:
    """고액 에너지 견적을 팀원과, 알림에서 들어온 팀장이 승인하면 주문할 수 있다"""
    deal = openQuotes(apiRequestContext, crmBoardPage, quoteDialog, username="J. Kim")
    quoteDialog.fillLine(0, "Solar Inverter 10kW (Energy)", 12)
    quoteDialog.button("Create quote").click()
    expect(quoteDialog.quote()).to_contain_text("Energy products need approval from the Energy team")
    expect(quoteDialog.quote()).to_contain_text("This amount needs approval from a team lead or above")
    quoteDialog.button("Approve as Energy team").click()
    expect(quoteDialog.error()).to_have_text("Only the ENERGY team can approve ENERGY products.")

    quoteDialog.close()
    crmBoardPage.setCurrentUser("Y. Jung", "password")
    crmBoardPage.openQuotes("Registration", deal.company)
    quoteDialog.button("Approve as Energy team").click()
    expect(quoteDialog.quote()).to_contain_text("Energy products approved by Y. Jung")
    quoteDialog.button("Approve amount").click()
    expect(quoteDialog.error()).to_have_text("Approving this amount requires TEAM_LEAD or above.")
    expect(quoteDialog.button("Place order")).to_be_disabled()

    quoteDialog.close()
    crmBoardPage.setCurrentUser("S. Lee", "password")
    crmBoardPage.notificationsButton().click()
    quoteDialog.dialog.get_by_role("button", name=deal.company).click()
    quoteDialog.button("Approve amount").click()
    expect(quoteDialog.quote()).to_contain_text("Amount approved by S. Lee")

    quoteDialog.close()
    crmBoardPage.setCurrentUser("J. Kim", "password")
    crmBoardPage.openQuotes("Registration", deal.company)
    quoteDialog.button("Place order").click()
    expect(quoteDialog.status()).to_have_text("Ordered")
