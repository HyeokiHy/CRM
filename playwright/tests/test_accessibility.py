from collections.abc import Callable

import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import APIRequestContext, Locator, Page, expect

from data import file_samples as files
from data.deal_test_data import DealTestData, newDeal
from data.quote_api import createQuote
from pages.crm_board_page import CrmBoardPage


PC, MOBILE = {"width": 1280, "height": 900}, {"width": 390, "height": 800}


def violations(page: Page) -> list[str]:
    """지금 화면을 axe로 검사한다. 숨은 화면은 검사하지 않는다."""
    return [
        f"{item['id']}: {node['html'][:120]}"
        for item in Axe().run(page).response["violations"] for node in item["nodes"]
    ]


def expectAccessible(page: Page) -> None:
    for viewport in (PC, MOBILE):
        page.set_viewport_size(viewport)
        assert violations(page) == [], viewport


def pressEnter(button: Locator) -> None:
    button.focus()
    button.press("Enter")


@pytest.fixture
def deal(apiRequestContext: APIRequestContext) -> DealTestData:
    """견적과 파일이 있는 Deal."""
    deal = newDeal(owner="J. Kim")
    quote = createQuote(apiRequestContext, deal, "AUT-200", 20)
    file = {"name": "quote.pdf", "mimeType": "application/pdf", "buffer": files.PDF}
    uploaded = apiRequestContext.post(f"/api/deals/{quote['dealId']}/attachments", multipart={"file": file})
    assert uploaded.status == 201
    return deal


def test_scanner_finds_real_problems(page: Page, crmBoardPage: CrmBoardPage) -> None:
    """접근성 검사가 이름 없는 입력칸과 흐린 글자를 실제로 찾아낸다"""
    page.evaluate("""() => document.querySelector(".controls").insertAdjacentHTML(
        "beforeend", '<input id="noName"><p style="color: #ccc">faint</p>')""")

    assert {item.split(":")[0] for item in violations(page)} == {"label", "color-contrast"}


def test_login_and_password_screens(page: Page, baseUrl: str, crmBoardPage: CrmBoardPage) -> None:
    """로그인 화면, 로그인 오류, 비밀번호 변경 화면에 접근성 문제가 없다"""
    page.get_by_role("button", name="Change password").click()
    expectAccessible(page)

    page.context.clear_cookies()
    page.goto(baseUrl)
    page.locator("#loginForm").get_by_label("User").fill("QA nobody")
    expectAccessible(page)
    page.locator("#loginForm").get_by_label("Password").fill("wrong-password")
    page.get_by_role("button", name="Log in").click()
    expect(page.get_by_role("alert")).to_be_visible()
    expectAccessible(page)


@pytest.mark.parametrize(
    ("name", "username", "search"),
    [("관리자", "Admin", ""), ("가려진 거래가 있는 영업사원", "J. Kim", ""), ("검색 결과 없음", "Admin", "QA nothing")],
    ids=["admin", "masked", "empty"],
)
def test_board(
    page: Page, crmBoardPage: CrmBoardPage, deal: DealTestData, name: str, username: str, search: str,
) -> None:
    """보드에 접근성 문제가 없다: {name}"""
    crmBoardPage.signInAs(username)
    expect(page.locator(".deal-card").first).to_be_visible()
    page.get_by_label("Search").fill(search)
    if search:
        expect(page.locator(".deal-card")).to_have_count(0)

    expectAccessible(page)


@pytest.mark.parametrize(
    ("name", "button", "content"),
    [
        ("영업기회 수정", "", "Delete"),
        ("거래 종료", "Close deal", "Loss reason"),
        ("견적", "Quotes", "Approve"),
        ("첨부 파일", "Files", "quote.pdf"),
        ("거래 이력", "History", "Deal created"),
        ("새 영업기회", "New Deal", "Save"),
        ("실적", "Dashboard", "Stage conversion"),
        ("고객사", "Customers", "Atlas Components"),
        ("변경 이력", "Change history", "Deal created"),
        ("사용자 관리", "Users", "J. Kim"),
        ("알림", "Notifications", "Notifications for"),
    ],
    ids=["edit", "close", "quotes", "files", "deal-history", "new-deal", "dashboard", "customers", "history", "users", "notifications"],
)
def test_dialog(
    page: Page, crmBoardPage: CrmBoardPage, deal: DealTestData, name: str, button: str, content: str,
) -> None:
    """창에 접근성 문제가 없고, 키보드로 열어 Esc로 닫으면 누르던 버튼으로 돌아온다: {name}"""
    crmBoardPage.open()
    card = crmBoardPage.dealCard("Registration", deal.company)
    openers = {
        "": card.locator(".deal-main"),
        "Notifications": crmBoardPage.notificationsButton(),
        **{name: card.get_by_role("button", name=name, exact=True) for name in ("Close deal", "Quotes", "Files", "History")},
    }
    opener = openers.get(button) or page.get_by_role("button", name=button, exact=True)

    pressEnter(opener)
    dialog = page.get_by_role("dialog")
    if button == "Close deal":
        dialog.get_by_role("radio", name="Lost").check()
    expect(dialog).to_contain_text(content)
    if button == "New Deal":
        dialog.get_by_role("combobox", name="Company").select_option("+ New customer")
        dialog.get_by_label("New customer name").fill("Atlas")
    if button == "Customers":
        dialog.locator("summary").first.click()

    expectAccessible(page)
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    expect(opener).to_be_focused()


def test_moving_deal_by_keyboard_keeps_focus_and_is_announced(
    page: Page, crmBoardPage: CrmBoardPage, dealAt: Callable[..., int],
) -> None:
    """키보드로 단계를 옮기면 포커스가 같은 버튼에 남고 결과를 읽어준다"""
    deal = newDeal()
    dealAt(deal, "AWARD")
    crmBoardPage.open()

    pressEnter(crmBoardPage.dealCard("Award", deal.company).get_by_role("button", name="Prev"))
    moved = crmBoardPage.dealCard("Go - No Go", deal.company)
    expect(moved.get_by_role("button", name="Prev")).to_be_focused()
    expect(page.locator("#boardStatus")).to_have_text(f"{deal.company} moved to Go - No Go.")

    pressEnter(moved.get_by_role("button", name="Next"))
    # Award에서는 Next를 누를 수 없으므로 카드의 첫 버튼으로 옮겨진다.
    expect(crmBoardPage.dealCard("Award", deal.company).locator(".deal-main")).to_be_focused()


def test_closing_deal_by_keyboard_keeps_focus_and_is_announced(
    page: Page, crmBoardPage: CrmBoardPage, dealAt: Callable[..., int],
) -> None:
    """키보드로 거래를 종료하면 포커스가 그 카드에 남고 결과를 읽어준다"""
    deal = newDeal()
    dealAt(deal)
    crmBoardPage.open()

    pressEnter(crmBoardPage.dealCard("Registration", deal.company).get_by_role("button", name="Close deal"))
    dialog = page.get_by_role("dialog")
    dialog.get_by_role("radio", name="Lost").press("Space")
    dialog.get_by_label("Loss reason").press("P")
    pressEnter(dialog.get_by_role("button", name="Close deal"))

    expect(page.locator("#boardStatus")).to_have_text(f"{deal.company} closed: Lost · Price.")
    expect(crmBoardPage.dealCard("Closed", deal.company).locator(".deal-main")).to_be_focused()


def test_deleting_deal_keeps_place_and_is_announced(
    page: Page, crmBoardPage: CrmBoardPage, dealAt: Callable[..., int],
) -> None:
    """거래를 지우면 포커스가 보드에 남고 결과를 읽어준다"""
    deal = newDeal()
    dealAt(deal)
    crmBoardPage.open()
    pressEnter(crmBoardPage.dealCard("Registration", deal.company).locator(".deal-main"))

    pressEnter(page.get_by_role("dialog").get_by_role("button", name="Delete"))

    expect(page.locator("#boardStatus")).to_have_text("Deal deleted.")
    expect(page.locator("#pipeline")).to_be_focused()


def test_search_result_count_is_announced(page: Page, crmBoardPage: CrmBoardPage, dealAt: Callable[..., int]) -> None:
    """검색하면 결과 건수를 읽어주고 검색칸에 계속 입력할 수 있다"""
    deal = newDeal()
    dealAt(deal)
    crmBoardPage.open()

    page.get_by_label("Search").fill(deal.company)

    expect(page.locator("#boardStatus")).to_have_text("1 deals shown")
    expect(page.get_by_label("Search")).to_be_focused()


def test_focus_stays_in_dialog_after_actions(page: Page, crmBoardPage: CrmBoardPage, deal: DealTestData) -> None:
    """창에서 처리하는 동안 버튼이 막히거나 사라져도 포커스를 잃지 않는다"""
    crmBoardPage.open()
    card = crmBoardPage.dealCard("Registration", deal.company)
    dialog = page.get_by_role("dialog")

    card.get_by_role("button", name="Quotes", exact=True).click()
    key = dialog.get_by_role("button", name="Automation product quote approval (test)")
    pressEnter(key)
    expect(dialog.get_by_label("Automation approval key")).not_to_have_value("")
    expect(key).to_be_focused()
    page.keyboard.press("Escape")

    card.get_by_role("button", name="Files", exact=True).click()
    pressEnter(dialog.get_by_role("article").get_by_role("button", name="Delete"))
    expect(dialog).to_contain_text("No files yet")
    expect(dialog.get_by_role("heading", name=f"{deal.company} files")).to_be_focused()


def test_loading_more_history_moves_focus_to_new_items(
    page: Page, apiRequestContext: APIRequestContext, crmBoardPage: CrmBoardPage, dealAt: Callable[..., int],
) -> None:
    """이력을 더 불러오면 새로 나온 첫 항목으로 포커스가 옮겨진다"""
    deal = newDeal()
    dealId = dealAt(deal)
    for value in range(1, 52):
        assert apiRequestContext.put(f"/api/deals/{dealId}", data=deal.apiPayload() | {"value": value}).status == 200
    crmBoardPage.open()
    crmBoardPage.dealCard("Registration", deal.company).get_by_role("button", name="History", exact=True).click()

    pressEnter(page.get_by_role("button", name="Load more"))

    expect(page.get_by_role("dialog").get_by_role("article").nth(50)).to_be_focused()


@pytest.mark.parametrize("language", ["en", "ko", "ja"])
def test_page_language_follows_selection(page: Page, crmBoardPage: CrmBoardPage, language: str) -> None:
    """고른 언어로 읽도록 페이지 언어가 바뀐다: {language}"""
    page.locator("#languageSelect").select_option(language)

    expect(page.locator("html")).to_have_attribute("lang", language)
    expect(page.locator(".deal-card").first).to_be_visible()
    assert violations(page) == []


def test_log_in_by_keyboard(page: Page, baseUrl: str) -> None:
    """마우스 없이 로그인하고, 로그인한 뒤에는 화면 제목부터 이어진다"""
    page.goto(baseUrl)
    expect(page.locator("#loginForm").get_by_label("User")).to_be_focused()
    page.keyboard.type("J. Kim")
    page.keyboard.press("Tab")
    page.keyboard.type("password")
    page.keyboard.press("Enter")

    expect(page.get_by_role("button", name="New Deal")).to_be_visible()
    expect(page.get_by_role("heading", level=1)).to_be_focused()
