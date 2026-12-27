from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from playwright.sync_api import APIRequestContext, Playwright

from data import file_samples as files
from data.deal_test_data import DealTestData, newDeal
from data.history_api import changesOf, historyAbout, historyOf
from data.quote_api import approveAmount, approveFamily, createQuote, placeOrder
from data.session import csrfToken, openSession


ApiAs = Callable[[str], APIRequestContext]


def actions(items: list[dict]) -> list[tuple[str, str]]:
    return [(item["action"], item["actor"]) for item in items]


def test_deal_changes_are_recorded(apiAs: ApiAs, apiRequestContext: APIRequestContext) -> None:
    """거래의 등록, 수정, 이동, 삭제를 누가 했는지와 바뀌기 전후의 값이 남는다"""
    deal = newDeal(owner="J. Kim")
    owner = apiAs("J. Kim")
    dealId = owner.post("/api/deals", data=deal.apiPayload()).json()["id"]
    edited = deal.apiPayload() | {"value": 99_000, "nextAction": "Call again"}
    assert owner.put(f"/api/deals/{dealId}", data=edited).status == 200
    assert apiAs("D. Yoon").patch(f"/api/deals/{dealId}/move", data={"direction": "next"}).status == 200
    assert apiRequestContext.delete(f"/api/deals/{dealId}").status == 204

    history = historyOf(apiRequestContext, dealId)

    assert actions(history) == [
        ("DEAL_DELETED", "Admin"), ("DEAL_MOVED", "D. Yoon"), ("DEAL_UPDATED", "J. Kim"), ("DEAL_CREATED", "J. Kim"),
    ]
    deleted, moved, updated, created = map(changesOf, history)
    assert created["company"] == (None, deal.company)
    assert updated == {"value": (str(deal.value), "99000"), "nextAction": (deal.nextAction, "Call again")}
    assert moved["stage"] == ("REGISTRATION", "ACCESS")
    assert set(moved) <= {"stage", "probability"}
    assert (deleted["company"], deleted["value"]) == ((deal.company, None), ("99000", None))
    assert {item["subject"] for item in history} == {deal.company}
    assert abs(datetime.now(UTC) - datetime.fromisoformat(history[0]["occurredAt"])) < timedelta(minutes=1)


def test_rejected_or_empty_changes_are_not_recorded(
    apiAs: ApiAs, apiRequestContext: APIRequestContext, dealAt: Callable[..., int],
) -> None:
    """거부된 요청과 달라진 것이 없는 저장은 이력에 남지 않는다"""
    deal = newDeal(owner="J. Kim", value=0)
    dealId = dealAt(deal)
    payload = deal.apiPayload()

    assert apiAs("Y. Jung").put(f"/api/deals/{dealId}", data=payload | {"value": 1}).status == 403
    assert apiAs("J. Kim").patch(f"/api/deals/{dealId}/move", data={"direction": "next"}).status == 400
    assert apiAs("J. Kim").put(f"/api/deals/{dealId}", data=payload).status == 200

    assert actions(historyOf(apiRequestContext, dealId)) == [("DEAL_CREATED", "Admin")]


def test_quote_approval_and_order_are_recorded(apiAs: ApiAs, apiRequestContext: APIRequestContext) -> None:
    """견적 작성, 제품군 승인, 금액 승인, 주문이 승인한 사람과 함께 남는다"""
    quote = createQuote(apiRequestContext, newDeal(owner="J. Kim"), "AUT-200", 20)
    assert approveFamily(apiAs("S. Lee"), quote["id"], "AUTOMATION").status == 200
    assert approveAmount(apiAs("C. Park"), quote["id"]).status == 200
    order = placeOrder(apiAs("J. Kim"), quote["id"]).json()

    history = historyOf(apiAs("J. Kim"), quote["dealId"])[:4]

    assert actions(history) == [
        ("ORDER_PLACED", "J. Kim"), ("QUOTE_AMOUNT_APPROVED", "C. Park"),
        ("QUOTE_APPROVED", "S. Lee"), ("QUOTE_CREATED", "Admin"),
    ]
    assert all(changesOf(item)["quote"] == (None, str(quote["id"])) for item in history)
    assert changesOf(history[0])["order"] == (None, order["orderNumber"])
    assert float(changesOf(history[1])["total"][1]) == quote["total"]
    assert changesOf(history[2])["family"] == (None, "AUTOMATION")


def test_test_key_approval_is_distinguished_and_key_is_hidden(apiRequestContext: APIRequestContext) -> None:
    """테스트 키로 한 승인은 따로 표시되고 키는 남지 않는다"""
    quote = createQuote(apiRequestContext, newDeal(), "AUT-200", 1)
    key = apiRequestContext.post(
        f"/api/quotes/{quote['id']}/test-approval-key", data={"family": "AUTOMATION"}).json()["key"]
    assert approveFamily(apiRequestContext, quote["id"], "AUTOMATION", key=key).status == 200

    history = historyOf(apiRequestContext, quote["dealId"])

    assert actions(history)[0] == ("QUOTE_APPROVED_WITH_TEST_KEY", "Admin")
    assert key not in str(history)


def test_file_changes_are_recorded(apiRequestContext: APIRequestContext, dealAt: Callable[..., int]) -> None:
    """첨부 파일을 올리고 지운 기록이 파일 이름과 함께 남는다"""
    dealId = dealAt(newDeal())
    uploaded = apiRequestContext.post(f"/api/deals/{dealId}/attachments", multipart={
        "file": {"name": "quote.pdf", "mimeType": "application/pdf", "buffer": files.PDF},
    })
    assert apiRequestContext.delete(f"/api/attachments/{uploaded.json()['id']}").status == 204

    history = historyOf(apiRequestContext, dealId)[:2]

    assert actions(history) == [("FILE_DELETED", "Admin"), ("FILE_UPLOADED", "Admin")]
    assert [changesOf(item) for item in history] == [{"fileName": (None, "quote.pdf")}] * 2


def test_customer_merge_keeps_old_names_and_details(
    apiAs: ApiAs, apiRequestContext: APIRequestContext, dealAt: Callable[..., int],
) -> None:
    """고객사를 합쳐도 거래마다 이전 이름이, 고객사 정보는 버려진 값까지 남는다"""
    old, target = newDeal(owner="J. Kim"), newDeal(owner="J. Kim")
    oldId, targetId = dealAt(old), dealAt(target)
    pm = apiAs("D. Yoon")
    for name, contact in ((old.company, "02-1"), (target.company, "02-2")):
        details = {"name": name, "address": f"{name} street", "contact": contact}
        assert pm.put("/api/customers/details", data=details).status == 204
    assert pm.patch("/api/customers", data={"name": old.company, "newName": target.company}).status == 204

    renamed = historyOf(apiRequestContext, oldId)[0]
    assert (renamed["action"], renamed["actor"]) == ("CUSTOMER_RENAMED", "D. Yoon")
    assert changesOf(renamed) == {"company": (old.company, target.company)}
    assert actions(historyOf(apiRequestContext, targetId)) == [("DEAL_CREATED", "Admin")]

    details = [item for item in historyAbout(apiRequestContext, old.company, target.company)
               if item["action"] == "CUSTOMER_DETAILS_CHANGED"]
    assert [(item["subject"], changesOf(item)["mainContact"]) for item in details] == [
        (old.company, ("02-1", None)), (target.company, (None, "02-2")), (old.company, (None, "02-1")),
    ]


def test_user_changes_are_recorded_without_passwords(
    playwright: Playwright, baseUrl: str, apiRequestContext: APIRequestContext,
) -> None:
    """사용자 변경은 남지만 비밀번호는 바꾼 사실만 남는다"""
    username = f"QA {uuid4().hex[:8]}"
    created = apiRequestContext.post("/api/users", data={"username": username, "password": "initial-1"})
    userId = created.json()["id"]
    user = openSession(playwright, baseUrl, username, "initial-1")
    assert user.put(
        "/api/session/password", data={"currentPassword": "initial-1", "newPassword": "changed-1"},
        headers={"X-XSRF-TOKEN": csrfToken(user)},
    ).status == 200
    user.dispose()
    assignment = {"jobLevel": "PM", "team": "ENERGY"}
    assert apiRequestContext.patch(f"/api/users/{userId}/assignment", data=assignment).status == 200
    temporary = apiRequestContext.post(f"/api/users/{userId}/password-reset").json()["temporaryPassword"]
    assert apiRequestContext.patch(
        f"/api/users/{userId}/assignment", data={"jobLevel": "SALES", "team": None}).status == 200

    history = historyAbout(apiRequestContext, username)

    assert actions(history) == [
        ("USER_ASSIGNED", "Admin"), ("PASSWORD_RESET", "Admin"), ("USER_ASSIGNED", "Admin"),
        ("PASSWORD_CHANGED", username), ("USER_CREATED", "Admin"),
    ]
    assert changesOf(history[2]) == {"jobLevel": ("SALES", "PM"), "team": (None, "ENERGY")}
    assert history[1]["changes"] == history[3]["changes"] == []
    assert all(secret not in str(history) for secret in ("initial-1", "changed-1", temporary, "$"))


@pytest.mark.parametrize(
    ("name", "actor", "visible"),
    [
        ("영업사원", "J. Kim", False), ("PM", "D. Yoon", False), ("팀장", "S. Lee", False),
        ("C레벨", "C. Park", False), ("관리자", "Admin", True),
    ],
    ids=["sales", "pm", "team-lead", "c-level", "admin"],
)
def test_only_admin_sees_user_history(
    playwright: Playwright, baseUrl: str, apiAs: ApiAs, apiRequestContext: APIRequestContext,
    name: str, actor: str, visible: bool,
) -> None:
    """사용자 생성, 직급·팀, 비밀번호 이력은 관리자만 본다: {name}"""
    username = f"QA {uuid4().hex[:8]}"
    created = apiRequestContext.post("/api/users", data={"username": username, "password": "initial-1"})
    userId = created.json()["id"]
    user = openSession(playwright, baseUrl, username, "initial-1")
    assert user.put(
        "/api/session/password", data={"currentPassword": "initial-1", "newPassword": "changed-1"},
        headers={"X-XSRF-TOKEN": csrfToken(user)},
    ).status == 200
    user.dispose()
    assert apiRequestContext.patch(
        f"/api/users/{userId}/assignment", data={"jobLevel": "SALES", "team": "ENERGY"}).status == 200
    assert apiRequestContext.post(f"/api/users/{userId}/password-reset").status == 200

    assert len(historyAbout(apiAs(actor), username)) == (4 if visible else 0)


def test_sales_sees_history_only_of_visible_deals(
    apiAs: ApiAs, apiRequestContext: APIRequestContext, dealAt: Callable[..., int],
) -> None:
    """영업사원은 지금 볼 수 있는 거래의 이력만 보고, 담당이 바뀌면 바로 반영된다"""
    own, other = newDeal(owner="J. Kim"), newDeal(owner="S. Lee")
    ownId, otherId = dealAt(own), dealAt(other)
    sales = apiAs("J. Kim")
    details = {"name": own.company, "contact": "02-120"}
    assert apiRequestContext.put("/api/customers/details", data=details).status == 204

    assert actions(historyAbout(sales, own.company, other.company)) == [("DEAL_CREATED", "Admin")]
    assert actions(historyOf(sales, ownId)) == [("DEAL_CREATED", "Admin")]
    assert sales.get(f"/api/history?dealId={otherId}").status == 403
    assert all(item["dealId"] for item in sales.get("/api/history").json()["items"])

    transferred = own.apiPayload() | {"owner": "S. Lee"}
    assert apiRequestContext.put(f"/api/deals/{ownId}", data=transferred).status == 200
    assert historyAbout(sales, own.company) == []
    assert sales.get(f"/api/history?dealId={ownId}").status == 403


@pytest.mark.parametrize(
    ("name", "actor", "status"),
    [("담당 영업사원", "J. Kim", 404), ("PM", "D. Yoon", 200), ("팀장", "S. Lee", 200), ("관리자", "Admin", 200)],
    ids=["sales", "pm", "team-lead", "admin"],
)
def test_history_of_deleted_deal(
    apiAs: ApiAs, dealAt: Callable[..., int], name: str, actor: str, status: int,
) -> None:
    """지워진 거래의 이력은 PM 이상과 관리자만 본다: {name}"""
    deal = newDeal(owner="J. Kim")
    dealId = dealAt(deal)
    assert apiAs("J. Kim").delete(f"/api/deals/{dealId}").status == 204

    assert apiAs(actor).get(f"/api/history?dealId={dealId}").status == status
    assert bool(historyAbout(apiAs(actor), deal.company)) is (status == 200)


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_history_cannot_be_changed(
    apiRequestContext: APIRequestContext, dealAt: Callable[..., int], method: str,
) -> None:
    """관리자도 이력을 고치거나 지울 수 없다: {method}"""
    history = historyOf(apiRequestContext, dealId := dealAt(newDeal()))

    assert apiRequestContext.fetch("/api/history", method=method, data={}).status == 405
    assert apiRequestContext.fetch(f"/api/history/{history[0]['id']}", method=method, data={}).status == 404
    assert historyOf(apiRequestContext, dealId) == history


def test_history_is_read_page_by_page(apiRequestContext: APIRequestContext, dealAt: Callable[..., int]) -> None:
    """이력은 최신순으로 50건씩 겹치거나 빠지지 않게 이어진다"""
    deal: DealTestData = newDeal()
    dealId = dealAt(deal)
    for value in range(1, 51):
        assert apiRequestContext.put(f"/api/deals/{dealId}", data=deal.apiPayload() | {"value": value}).status == 200

    first = apiRequestContext.get(f"/api/history?dealId={dealId}").json()
    second = apiRequestContext.get(f"/api/history?dealId={dealId}&before={first['items'][-1]['id']}").json()

    assert (len(first["items"]), first["hasMore"]) == (50, True)
    assert [changesOf(item)["value"][1] for item in first["items"]] == [str(value) for value in range(50, 0, -1)]
    assert (actions(second["items"]), second["hasMore"]) == ([("DEAL_CREATED", "Admin")], False)
