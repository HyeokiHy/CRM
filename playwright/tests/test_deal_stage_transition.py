from collections.abc import Callable

import pytest
from playwright.sync_api import APIRequestContext, Page, Response, expect

from data.deal_api import addOrder
from data.deal_test_data import newDeal
from data.quote_api import createQuote
from pages.close_dialog import CloseDialog
from pages.crm_board_page import CrmBoardPage
from pages.deal_dialog import DealDialog


def moveDeal(
    page: Page, board: CrmBoardPage, stageName: str, company: str, direction: str,
) -> Response:
    with page.expect_response(
        lambda response: "/move" in response.url
        and response.request.method == "PATCH",
    ) as responseInfo:
        board.moveDeal(stageName, company, direction)
    return responseInfo.value


def moveNext(page: Page, board: CrmBoardPage, stageName: str, company: str) -> Response:
    return moveDeal(page, board, stageName, company, "next")


def test_registration_to_access_rejects_zero_budget(
    page: Page,
    crmBoardPage: CrmBoardPage,
    dealAt: Callable[..., int],
) -> None:
    """예산이 0이면 화면에서 Access로 이동할 수 없다"""
    deal = newDeal(value=0)
    dealAt(deal)
    crmBoardPage.open()

    response = moveNext(page, crmBoardPage, "Registration", deal.company)

    assert response.status == 400
    assert response.json()["message"] == (
        "Registration to Access requires customer information and a budget value."
    )
    crmBoardPage.expectDealInStage("Registration", deal.company)
    crmBoardPage.expectDealNotInStage("Access", deal.company)


@pytest.mark.parametrize("missingField", ["opportunityLocation", "expectedItems"])
def test_access_to_go_no_go_requires_location_and_expected_items(
    page: Page,
    crmBoardPage: CrmBoardPage,
    dealAt: Callable[..., int],
    missingField: str,
) -> None:
    """필요한 정보가 없으면 Go - No Go로 이동할 수 없다: {missingField}"""
    deal = newDeal(**{missingField: ""})
    dealAt(deal, "ACCESS")
    crmBoardPage.open()

    response = moveNext(page, crmBoardPage, "Access", deal.company)

    assert response.status == 400
    assert response.json()["message"] == (
        "Access to Go - No Go requires opportunity location and expected items or materials."
    )
    crmBoardPage.expectDealInStage("Access", deal.company)
    crmBoardPage.expectDealNotInStage("Go - No Go", deal.company)


def test_go_no_go_to_award_requires_admin_and_allows_admin_approval(
    page: Page,
    crmBoardPage: CrmBoardPage,
    dealAt: Callable[..., int],
) -> None:
    """관리자만 Go - No Go에서 Award로 승인할 수 있다"""
    deal = newDeal()
    dealAt(deal, "GO_NO_GO")
    crmBoardPage.signInAs("J. Kim")

    rejected = moveNext(page, crmBoardPage, "Go - No Go", deal.company)

    assert rejected.status == 403
    assert rejected.json()["message"] == (
        "Only an admin can approve a Go - No Go deal for Award."
    )
    crmBoardPage.expectDealInStage("Go - No Go", deal.company)

    crmBoardPage.signInAs("Admin")
    approved = moveNext(page, crmBoardPage, "Go - No Go", deal.company)

    assert approved.status == 200
    assert approved.json()["stageCode"] == "AWARD"
    assert approved.json()["probability"] == 75
    crmBoardPage.expectDealInStage("Award", deal.company)


def test_award_deal_with_order_is_closed_as_won(
    crmBoardPage: CrmBoardPage,
    closeDialog: CloseDialog,
    apiRequestContext: APIRequestContext,
    dealAt: Callable[..., int],
) -> None:
    """화면에서 주문이 없으면 수주로 종료할 수 없고, 주문한 뒤에는 카드에 수주가 표시된다"""
    deal = newDeal(owner="J. Kim")
    dealId = dealAt(deal, "AWARD")
    crmBoardPage.signInAs("J. Kim")
    expect(crmBoardPage.dealCard("Award", deal.company).get_by_role("button", name="Next", exact=True)).to_be_disabled()
    crmBoardPage.openCloseDeal("Award", deal.company)
    closeDialog.outcome("Won").check()
    expect(closeDialog.lossReason()).to_be_hidden()
    closeDialog.submit()
    expect(closeDialog.error()).to_have_text("A deal needs an order to be closed as won.")

    addOrder(apiRequestContext, dealId)
    closeDialog.submit()

    closeDialog.expectClosed()
    expect(crmBoardPage.dealCard("Closed", deal.company).locator(".outcome")).to_have_text("Won")
    crmBoardPage.expectDealNotInStage("Award", deal.company)


def test_deal_is_closed_as_lost_with_reason(
    crmBoardPage: CrmBoardPage,
    closeDialog: CloseDialog,
    dealAt: Callable[..., int],
) -> None:
    """화면에서 초기 단계의 거래는 실주만 고를 수 있고, 이유를 골라야 종료된다"""
    deal = newDeal(owner="J. Kim")
    dealAt(deal)
    crmBoardPage.signInAs("J. Kim")
    crmBoardPage.openCloseDeal("Registration", deal.company)
    expect(closeDialog.outcome("Won")).to_be_disabled()
    closeDialog.outcome("Lost").check()
    closeDialog.submit()
    assert closeDialog.lossReason().evaluate("element => element.validity.valueMissing") is True
    closeDialog.expectOpen()

    closeDialog.lossReason().select_option("Competitor")
    closeDialog.submit()

    closeDialog.expectClosed()
    card = crmBoardPage.dealCard("Closed", deal.company)
    expect(card.locator(".outcome")).to_have_text("Lost · Competitor")
    expect(card.get_by_role("button", name="Close deal")).to_be_disabled()


def test_approval_count_follows_loss_and_reopening(
    page: Page,
    crmBoardPage: CrmBoardPage,
    closeDialog: CloseDialog,
    apiRequestContext: APIRequestContext,
    apiAs: Callable[[str], APIRequestContext],
) -> None:
    """화면에서 실주로 종료하면 알림의 승인 건수가 바로 줄고, 되돌리면 다시 늘어난다"""
    deal = newDeal(owner="M. Han")
    createQuote(apiRequestContext, deal, "ENE-300", 1)
    count = len(apiAs("M. Han").get("/api/quotes/pending-approvals").json())
    crmBoardPage.signInAs("M. Han")
    badge = page.locator("#pendingApprovalCount")
    expect(badge).to_have_text(str(count))

    crmBoardPage.openCloseDeal("Registration", deal.company)
    closeDialog.outcome("Lost").check()
    closeDialog.lossReason().select_option("Price")
    closeDialog.submit()
    if count > 1:
        expect(badge).to_have_text(str(count - 1))
    else:
        expect(badge).to_be_hidden()

    crmBoardPage.moveDeal("Closed", deal.company, "back")
    expect(badge).to_be_visible()
    expect(badge).to_have_text(str(count))


def test_lost_deal_can_still_be_edited(
    crmBoardPage: CrmBoardPage,
    dealDialog: DealDialog,
    dealAt: Callable[..., int],
) -> None:
    """실주한 거래는 확률이 0%로 잠기고 다른 항목은 저장된다"""
    deal = newDeal()
    dealAt(deal, "CLOSED")
    crmBoardPage.open()
    crmBoardPage.openDeal("Closed", deal.company)
    expect(dealDialog.field("Probability")).to_be_disabled()
    expect(dealDialog.field("Probability")).to_have_value("0")

    dealDialog.field("Next action").fill("Ask again next year")
    dealDialog.submit()

    dealDialog.expectClosed()
    expect(crmBoardPage.dealCard("Closed", deal.company)).to_contain_text("Ask again next year")


def test_deal_can_be_moved_back_until_first_stage(
    page: Page,
    crmBoardPage: CrmBoardPage,
    dealAt: Callable[..., int],
) -> None:
    """이전 버튼으로 되돌리고, 첫 단계에서는 이전 버튼을 쓸 수 없다"""
    deal = newDeal()
    dealAt(deal, "ACCESS")
    crmBoardPage.signInAs("J. Kim")

    moved = moveDeal(page, crmBoardPage, "Access", deal.company, "back")

    assert moved.status == 200
    crmBoardPage.expectDealInStage("Registration", deal.company)
    crmBoardPage.expectDealNotInStage("Access", deal.company)
    expect(
        crmBoardPage.dealCard("Registration", deal.company).get_by_role("button", name="Prev", exact=True)
    ).to_be_disabled()


def test_rejected_move_shows_reason(
    crmBoardPage: CrmBoardPage,
    dealAt: Callable[..., int],
) -> None:
    """단계 이동이 거부되면 화면에 이유를 보여준다"""
    deal = newDeal(owner="J. Kim")
    dealAt(deal, "CLOSED")
    crmBoardPage.signInAs("S. Lee")

    message = crmBoardPage.alertAfter(lambda: crmBoardPage.moveDeal("Closed", deal.company, "back"))

    assert message == "Only the deal owner or an admin can reopen a Closed deal."
    crmBoardPage.expectDealInStage("Closed", deal.company)


def test_edit_form_locks_stage_but_saves_other_fields(
    crmBoardPage: CrmBoardPage,
    dealDialog: DealDialog,
    dealAt: Callable[..., int],
) -> None:
    """수정 화면에서 단계는 잠기고 다른 항목은 저장된다"""
    deal = newDeal()
    dealAt(deal, "ACCESS")
    crmBoardPage.open()

    crmBoardPage.openDeal("Access", deal.company)
    expect(dealDialog.stage()).to_be_disabled()
    expect(dealDialog.stage()).to_have_value("ACCESS")
    expect(dealDialog.stage()).to_have_accessible_description(
        "To change the stage, use Prev, Next, or Close deal on the board."
    )
    dealDialog.field("Next action").fill("Updated action")
    dealDialog.submit()

    dealDialog.expectClosed()
    expect(crmBoardPage.dealCard("Access", deal.company)).to_contain_text("Updated action")


def test_new_deal_form_offers_registration_and_access(
    crmBoardPage: CrmBoardPage,
    dealDialog: DealDialog,
    dealAt: Callable[..., int],
) -> None:
    """새 영업기회 화면에서는 등록과 접근 단계만 고를 수 있고, 거부되면 이유가 보인다"""
    deal = newDeal()
    dealAt(deal, "ACCESS")
    crmBoardPage.signInAs("J. Kim")
    crmBoardPage.openDeal("Access", deal.company)
    dealDialog.close()

    crmBoardPage.newDealButton().click()

    expect(dealDialog.stage()).to_have_value("REGISTRATION")
    expect(dealDialog.stage()).to_have_accessible_description(
        "Start at Access only for a repeat order from an existing customer, or if you are a PM or above."
    )
    assert dealDialog.stage().locator("option:enabled").all_inner_texts() == ["Registration", "Access"]
    dealDialog.fillDeal(newDeal().formValues())
    dealDialog.stage().select_option("ACCESS")
    expect(dealDialog.field("Probability")).to_have_value("45")
    assert crmBoardPage.alertAfter(dealDialog.submit).startswith("Only a PM or above can start at Access")
    dealDialog.expectOpen()


def test_pm_starts_deal_at_access(crmBoardPage: CrmBoardPage, dealDialog: DealDialog) -> None:
    """PM이 화면에서 접근 단계로 바로 등록하면 보드의 접근 단계에 나타난다"""
    deal = newDeal()
    crmBoardPage.signInAs("D. Yoon")
    crmBoardPage.newDealButton().click()
    dealDialog.fillDeal(deal.formValues())
    dealDialog.stage().select_option("ACCESS")
    dealDialog.submit()

    dealDialog.expectClosed()
    crmBoardPage.expectDealInStage("Access", deal.company)


def test_only_owner_can_edit_and_delete_from_dialog(
    crmBoardPage: CrmBoardPage,
    dealDialog: DealDialog,
    dealAt: Callable[..., int],
) -> None:
    """다른 사용자는 화면에서 수정·삭제할 수 없고 담당자는 삭제할 수 있다"""
    deal = newDeal(owner="J. Kim")
    dealAt(deal)
    crmBoardPage.open()
    reason = "Only the deal owner or an admin can edit or delete a deal."

    crmBoardPage.signInAs("S. Lee")
    crmBoardPage.openDeal("Registration", deal.company)
    assert crmBoardPage.alertAfter(dealDialog.submit) == reason
    assert crmBoardPage.alertAfter(dealDialog.delete) == reason
    dealDialog.close()

    crmBoardPage.signInAs("J. Kim")
    crmBoardPage.openDeal("Registration", deal.company)
    dealDialog.delete()
    dealDialog.expectClosed()
    crmBoardPage.expectDealNotInStage("Registration", deal.company)
