from collections.abc import Callable

from playwright.sync_api import APIRequestContext

from data.deal_test_data import newDeal
from data.quote_api import createQuote, notificationsFor, placeOrder, waitForNotifications


def test_order_notifies_deal_owner_once(
    apiRequestContext: APIRequestContext, apiAs: Callable[[str], APIRequestContext],
) -> None:
    """주문이 확정되면 담당자에게만 알림이 하나 생긴다"""
    deal = newDeal(owner="M. Han")
    quoteId = createQuote(apiRequestContext, deal, "PKG-100", 50)["id"]
    assert notificationsFor(apiAs("M. Han"), deal) == []

    ordered = placeOrder(apiRequestContext, quoteId)
    assert ordered.status == 200
    [notification] = waitForNotifications(apiAs("M. Han"), deal)
    assert notification["recipient"] == "M. Han"
    assert notification["orderNumber"] == ordered.json()["orderNumber"]
    assert notification["total"] == 5_500

    assert placeOrder(apiRequestContext, quoteId).status == 409
    # 알림이 생기지 않는 것은 기다려서 확인할 수 없어, 뒤이은 주문의 알림이 온 시점에 확인한다.
    nextDeal = newDeal(owner="M. Han")
    nextQuoteId = createQuote(apiRequestContext, nextDeal, "PKG-100", 1)["id"]
    assert placeOrder(apiRequestContext, nextQuoteId).status == 200
    waitForNotifications(apiAs("M. Han"), nextDeal)
    assert len(notificationsFor(apiAs("M. Han"), deal)) == 1
    assert notificationsFor(apiRequestContext, deal) == []


def test_rejected_order_does_not_notify(
    apiRequestContext: APIRequestContext, apiAs: Callable[[str], APIRequestContext],
) -> None:
    """거부된 주문은 알림을 만들지 않는다"""
    deal = newDeal(owner="M. Han")
    quoteId = createQuote(apiRequestContext, deal, "ENE-300", 1)["id"]
    assert placeOrder(apiRequestContext, quoteId).status == 403

    nextDeal = newDeal(owner="M. Han")
    nextQuoteId = createQuote(apiRequestContext, nextDeal, "PKG-100", 1)["id"]
    assert placeOrder(apiRequestContext, nextQuoteId).status == 200
    waitForNotifications(apiAs("M. Han"), nextDeal)
    assert notificationsFor(apiAs("M. Han"), deal) == []
