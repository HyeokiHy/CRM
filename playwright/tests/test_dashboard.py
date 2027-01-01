from collections.abc import Callable

from playwright.sync_api import Page, expect

from data.deal_api import createWonDeal
from data.deal_test_data import newDeal
from data.quote_api import createQuote
from pages.crm_board_page import CrmBoardPage


def test_pm_sees_all_teams(page: Page, crmBoardPage: CrmBoardPage, apiAs: Callable, dealAt: Callable[..., int]) -> None:
    """PM이 대시보드에서 팀별 매출, 전환율, 승인 대기를 본다"""
    dealAt(newDeal(owner="S. Lee"), "ACCESS")
    dealAt(newDeal(owner="Y. Jung"), "CLOSED")
    createWonDeal(apiAs("Admin"), newDeal(owner="S. Lee"))
    createQuote(apiAs("Admin"), newDeal(owner="S. Lee"), "AUT-200", 20)
    summary = apiAs("D. Yoon").get("/api/dashboard").json()
    crmBoardPage.signInAs("D. Yoon")
    page.get_by_role("button", name="Dashboard", exact=True).click()
    dialog = page.get_by_role("dialog", name="Dashboard")

    revenue = dialog.get_by_role("table", name="Revenue by team")
    results = dialog.get_by_role("table", name="Won and lost")
    for sales, name in [(item, {"AUTOMATION": "Automation", "ENERGY": "Energy"}.get(item["team"])) for item in summary["teams"]]:
        if name:
            cells = [str(sales["openDeals"]), *(f"${sales[key]:,.0f}" for key in ("openValue", "expectedRevenue"))]
            expect(revenue.get_by_role("row", name=name).get_by_role("cell")).to_have_text(cells)
            rate = "-" if sales["winRate"] is None else f"{sales['winRate']:g}%"
            cells = [str(sales["wonDeals"]), f"${sales['wonValue']:,.0f}", str(sales["lostDeals"]), f"${sales['lostValue']:,.0f}", rate]
            expect(results.get_by_role("row", name=name).get_by_role("cell")).to_have_text(cells)
    expect(revenue.get_by_role("row", name="Total").get_by_role("cell").first).to_have_text(str(summary["total"]["openDeals"]))

    price = next(item for item in summary["lossReasons"] if item["reason"] == "PRICE")
    expect(dialog.get_by_role("table", name="Loss reasons").get_by_role("row", name="Price").get_by_role("cell")).to_have_text(
        [str(price["deals"]), f"${price['value']:,.0f}"])

    first = summary["stages"][0]
    expect(dialog.get_by_role("table", name="Stage conversion").get_by_role("row").nth(1).get_by_role("cell")).to_have_text(
        [str(first["deals"]), str(first["advanced"]), f"{first['rate']:g}%"])
    expect(dialog).to_contain_text(f"{summary['waiting']['quotes']} quotes are waiting for approval.")
    expect(dialog.get_by_role("table", name="Waiting for approval")).to_contain_text("Automation team")
    expect(dialog).not_to_contain_text("Only deals you can see are counted")


def test_sales_sees_own_team_and_is_told_so(page: Page, crmBoardPage: CrmBoardPage, dealAt: Callable[..., int]) -> None:
    """영업사원은 본인 팀의 실적만 보고, 다른 팀의 거래가 빠졌다는 안내를 읽는다"""
    dealAt(newDeal(owner="S. Lee", value=876_543))
    dealAt(newDeal(owner="M. Han"))
    crmBoardPage.signInAs("Y. Jung")
    page.get_by_role("button", name="Dashboard", exact=True).click()
    dialog = page.get_by_role("dialog", name="Dashboard")

    expect(dialog).to_contain_text("Only deals you can see are counted")
    expect(dialog.get_by_role("table", name="Revenue by team").get_by_role("rowheader")).to_have_text(["Energy", "Total"])
