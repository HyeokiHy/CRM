from collections.abc import Callable

from playwright.sync_api import APIRequestContext, Page, expect

from data.deal_api import closeDeal
from data.deal_test_data import newDeal
from pages.crm_board_page import CrmBoardPage


def test_sales_reads_history_of_own_deal(
    page: Page, apiRequestContext: APIRequestContext, crmBoardPage: CrmBoardPage, dealAt: Callable[..., int],
) -> None:
    """영업사원이 카드에서 단계를 옮긴 사람과 바뀐 값을 본다"""
    deal, hidden = newDeal(owner="J. Kim", value=85_000), newDeal(owner="S. Lee")
    dealId = dealAt(deal)
    dealAt(hidden)
    assert apiRequestContext.patch(f"/api/deals/{dealId}/move", data={"direction": "next"}).status == 200
    crmBoardPage.signInAs("J. Kim")

    crmBoardPage.dealCard("Access", deal.company).get_by_role("button", name="History", exact=True).click()

    dialog = page.get_by_role("dialog", name=f"{deal.company} history")
    items = dialog.get_by_role("article")
    expect(items).to_have_count(2)
    expect(items.nth(0)).to_contain_text("Stage changed")
    expect(items.nth(0)).to_contain_text("Admin")
    expect(items.nth(0)).to_contain_text("Stage: Registration → Access")
    expect(items.nth(1)).to_contain_text("Value: $85,000")

    dialog.get_by_role("button", name="Close").click()
    assert closeDeal(apiRequestContext, dealId, "LOST", "BUDGET").status == 200
    crmBoardPage.open()
    crmBoardPage.dealCard("Closed", deal.company).get_by_role("button", name="History", exact=True).click()
    expect(items).to_have_count(3)
    expect(items.nth(0)).to_contain_text("Closed as lost")
    expect(items.nth(0)).to_contain_text("Result: Lost")
    expect(items.nth(0)).to_contain_text("Loss reason: Budget")

    dialog.get_by_role("button", name="Close").click()
    masked = page.locator(".deal-card").filter(has_text="S. Lee").first
    expect(masked.get_by_role("button", name="History", exact=True)).to_be_disabled()


def test_pm_loads_more_of_whole_history(
    page: Page, apiRequestContext: APIRequestContext, crmBoardPage: CrmBoardPage, dealAt: Callable[..., int],
) -> None:
    """PM이 전체 이력을 열고 더 보기로 이어서 읽는다"""
    deal = newDeal()
    dealId = dealAt(deal)
    for value in range(1, 52):
        assert apiRequestContext.put(f"/api/deals/{dealId}", data=deal.apiPayload() | {"value": value}).status == 200
    crmBoardPage.signInAs("D. Yoon")

    page.get_by_role("button", name="Change history", exact=True).click()
    items = page.get_by_role("dialog", name="Change history").get_by_role("article")

    expect(items).to_have_count(50)
    expect(items.first).to_contain_text(deal.company)
    page.get_by_role("button", name="Load more").click()
    expect(items.nth(50)).to_contain_text("Value: ")
    expect(items.nth(51)).to_contain_text("Deal created")
