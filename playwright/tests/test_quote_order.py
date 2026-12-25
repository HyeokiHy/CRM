from playwright.sync_api import APIRequestContext, expect

from data.deal_test_data import newDeal
from pages.crm_board_page import CrmBoardPage
from pages.quote_dialog import QuoteDialog


def openQuotes(
    api: APIRequestContext,
    board: CrmBoardPage,
    dialog: QuoteDialog,
) -> None:
    deal = newDeal()
    assert api.post("/api/deals", data=deal.apiPayload()).status == 201
    board.open()
    board.dealCard("Registration", deal.company).get_by_role(
        "button", name="Quotes", exact=True,
    ).click()
    dialog.expectReady()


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
    """에너지 제품 견적은 승인 키를 넣어야 주문할 수 있다"""
    openQuotes(apiRequestContext, crmBoardPage, quoteDialog)
    quoteDialog.fillLine(0, "Solar Inverter 10kW (Energy)", 10)
    quoteDialog.button("Create quote").click()

    expect(quoteDialog.status()).to_have_text("Approval required")
    expect(quoteDialog.quote()).to_contain_text("Energy products need approval from M. Han")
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
