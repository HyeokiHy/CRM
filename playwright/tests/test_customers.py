from collections.abc import Callable
from uuid import uuid4

from playwright.sync_api import APIRequestContext, Page, expect

from data.deal_test_data import DealTestData, newDeal
from data.quote_api import createQuote, placeOrder
from pages.crm_board_page import CrmBoardPage
from pages.deal_dialog import DealDialog


def test_repeat_order_uses_customer_from_list(
    apiRequestContext: APIRequestContext, crmBoardPage: CrmBoardPage, dealDialog: DealDialog,
) -> None:
    """영업사원이 목록에서 기존 고객사를 골라 접근 단계로 재주문을 시작한다"""
    customer = newDeal(owner="J. Kim")
    hidden = newDeal(owner="S. Lee")
    placeOrder(apiRequestContext, createQuote(apiRequestContext, customer, "PKG-100", 1)["id"])
    createQuote(apiRequestContext, hidden, "PKG-100", 1)
    crmBoardPage.signInAs("J. Kim")
    crmBoardPage.newDealButton().click()

    options = dealDialog.customer().locator("option")
    expect(options.filter(has_text=customer.company)).to_have_count(1)
    expect(options.filter(has_text=hidden.company)).to_have_count(0)
    dealDialog.enterNewCustomer(customer.company[:-2])
    expect(dealDialog.dialog.get_by_text(f"Already in the list: {customer.company}")).to_be_visible()

    dealDialog.fillDeal(customer.formValues())
    dealDialog.customer().select_option(customer.company)
    expect(dealDialog.field("New customer name")).to_be_hidden()
    dealDialog.stage().select_option("ACCESS")
    dealDialog.submit()

    dealDialog.expectClosed()
    crmBoardPage.expectDealInStage("Access", customer.company)


def test_customer_dialog_shows_history_and_merges(
    page: Page, apiRequestContext: APIRequestContext, crmBoardPage: CrmBoardPage, dealAt: Callable[..., int],
) -> None:
    """PM이 고객사 창에서 주문 이력을 보고 나뉜 고객사를 합친다"""
    token = uuid4().hex[:8]
    full = DealTestData(company=f"QA Merge Components {token}")
    short = DealTestData(company=f"QA Merge {token}")
    order = placeOrder(apiRequestContext, createQuote(apiRequestContext, full, "PKG-100", 2)["id"]).json()
    dealAt(short)
    crmBoardPage.signInAs("D. Yoon")
    page.get_by_role("button", name="Customers", exact=True).click()
    cards = page.get_by_role("dialog").locator(".customer-card")

    card = cards.filter(has_text=full.company)
    expect(card).to_contain_text("Deals 1 · Orders 1 · Ordered $240")
    card.locator("summary").click()
    expect(card.get_by_text(order["orderNumber"])).to_be_visible()

    old = cards.filter(has_text=short.company)
    old.locator("summary").click()
    old.get_by_label("Customer name").fill(full.company)
    assert "Merge all deals" in crmBoardPage.alertAfter(lambda: old.get_by_role("button", name="Rename").click())

    expect(old).to_have_count(0)
    expect(card).to_contain_text("Deals 2 · Orders 1 · Ordered $240")


def test_pm_enters_details_and_sales_reads_them(
    page: Page, crmBoardPage: CrmBoardPage, dealAt: Callable[..., int],
) -> None:
    """PM이 입력한 고객사 정보를 담당 영업사원이 볼 수 있다"""
    deal = newDeal(owner="J. Kim")
    dealAt(deal)
    card = page.get_by_role("dialog").locator(".customer-card").filter(has_text=deal.company)

    def openCustomer(username: str) -> None:
        crmBoardPage.signInAs(username)
        page.get_by_role("button", name="Customers", exact=True).click()
        card.locator("summary").click()

    openCustomer("J. Kim")
    expect(card).to_contain_text("No customer details to show.")

    openCustomer("D. Yoon")
    card.get_by_label("Address").fill("110 Sejong-daero, Seoul")
    card.get_by_label("Business number").fill("1234567890")
    card.get_by_label("Main contact").fill("02-120")
    card.get_by_role("button", name="Save details").click()
    expect(card.get_by_role("status")).to_have_text("Details saved")

    openCustomer("J. Kim")
    expect(card).to_contain_text("Address: 110 Sejong-daero, Seoul")
    expect(card).to_contain_text("Business number: 123-45-67890")
    expect(card).to_contain_text("Main contact: 02-120")
    expect(card.get_by_role("textbox")).to_have_count(0)


def test_sales_cannot_rename_customer(page: Page, crmBoardPage: CrmBoardPage) -> None:
    """영업사원의 고객사 창에는 이름 변경이 없다"""
    crmBoardPage.signInAs("J. Kim")
    page.get_by_role("button", name="Customers", exact=True).click()
    card = page.get_by_role("dialog").locator(".customer-card").filter(has_text="Atlas Components")
    card.locator("summary").click()

    expect(card.locator(".customer-deal").first).to_be_visible()
    expect(card.get_by_role("button", name="Rename")).to_have_count(0)
