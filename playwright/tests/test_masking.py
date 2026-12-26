from collections.abc import Callable

from playwright.sync_api import Page, expect

from data.deal_test_data import newDeal
from pages.crm_board_page import CrmBoardPage


def test_board_hides_other_team_customer_and_amount(
    page: Page, crmBoardPage: CrmBoardPage, dealAt: Callable[..., int],
) -> None:
    """영업사원의 보드에서 다른 팀 거래는 고객사와 금액이 가려지고 단계를 옮길 수 없으며 합계에서 빠진다"""
    deal = newDeal(owner="S. Lee", value=123_456)
    dealId = dealAt(deal, "ACCESS")

    crmBoardPage.signInAs("J. Kim")

    card = page.locator(f'.deal-card[data-id="{dealId}"]')
    expect(card).to_contain_text("Hidden customer")
    expect(card).to_contain_text("S. Lee - Dec 31, 2026")
    expect(card.locator(".value")).to_have_text("Hidden")
    expect(card.locator(".deal-main")).to_be_disabled()
    for name in ("Files", "Prev", "Next"):
        expect(card.get_by_role("button", name=name)).to_be_disabled()
    expect(page.locator("body")).not_to_contain_text(deal.company)
    expect(page.get_by_text("Deals of other teams hide customer and amount")).to_be_visible()

    page.get_by_label("Search").fill("S. Lee")
    expect(crmBoardPage.dealCard("Registration", "Atlas Components")).to_have_count(0)
    expect(page.locator("#totalValue")).to_have_text("$0")
    expect(page.locator("#activeAccounts")).to_have_text("0")

    card.get_by_role("button", name="Quotes").click()
    dialog = page.get_by_role("dialog")
    expect(dialog.get_by_role("heading", name="Quotes for Hidden customer")).to_be_visible()
    expect(dialog.get_by_role("button", name="Create Quote")).to_be_hidden()
