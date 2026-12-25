from collections.abc import Callable

import pytest
from playwright.sync_api import APIRequestContext

from data.deal_api import ADMIN, moveDeal, user
from data.deal_test_data import newDeal


def test_deals_api_supports_create_read_update_and_delete(
    apiRequestContext: APIRequestContext,
) -> None:
    """영업기회를 등록하고 담당자가 조회, 수정, 삭제할 수 있다"""
    deal = newDeal(owner="J. Kim")
    owner = user("J. Kim")
    created = apiRequestContext.post("/api/deals", data=deal.apiPayload())
    assert created.status == 201
    createdBody = created.json()
    dealId = createdBody["id"]
    assert createdBody["company"] == deal.company
    assert createdBody["stageCode"] == "REGISTRATION"

    retrieved = apiRequestContext.get(f"/api/deals/{dealId}")
    assert retrieved.status == 200
    assert retrieved.json()["id"] == dealId
    assert retrieved.json()["company"] == deal.company

    updatePayload = deal.apiPayload() | {
        "company": f"{deal.company} Updated",
        "value": 125_000,
        "probability": 20,
    }
    updated = apiRequestContext.put(f"/api/deals/{dealId}", data=updatePayload | owner)
    assert updated.status == 200
    assert updated.json()["company"] == updatePayload["company"]
    assert updated.json()["value"] == 125_000
    assert updated.json()["probability"] == 20

    deleted = apiRequestContext.delete(f"/api/deals/{dealId}", data=owner)
    assert deleted.status == 204
    notFound = apiRequestContext.get(f"/api/deals/{dealId}")
    assert notFound.status == 404
    assert notFound.json()["message"] == "Deal not found."


@pytest.mark.parametrize("stage", ["ACCESS", "GO_NO_GO", "AWARD", "CLOSED"])
def test_deal_cannot_be_created_after_registration(
    apiRequestContext: APIRequestContext, stage: str,
) -> None:
    """{stage} 단계로는 영업기회를 만들 수 없다"""
    deal = newDeal(stage=stage)

    rejected = apiRequestContext.post("/api/deals", data=deal.apiPayload())

    assert rejected.status == 400
    assert rejected.json()["message"] == "New deals must start at Registration."
    assert apiRequestContext.get("/api/deals", params={"search": deal.company}).json() == []


@pytest.mark.parametrize(
    ("case", "actor", "status"),
    [
        ("다른 사용자는", user("S. Lee"), 403),
        ("비밀번호가 틀리면", {"username": "J. Kim", "password": "wrong"}, 401),
        ("로그인 정보가 없으면", {}, 400),
    ],
    ids=["other-user", "wrong-password", "no-credentials"],
)
def test_edit_and_delete_require_owner_or_admin(
    apiRequestContext: APIRequestContext,
    dealAt: Callable[..., int],
    case: str,
    actor: dict[str, str],
    status: int,
) -> None:
    """{case} 영업기회를 수정하거나 삭제할 수 없다"""
    deal = newDeal(owner="J. Kim")
    dealId = dealAt(deal)

    takeover = deal.apiPayload() | {"owner": "S. Lee"} | actor
    updated = apiRequestContext.put(f"/api/deals/{dealId}", data=takeover)
    deleted = apiRequestContext.delete(f"/api/deals/{dealId}", data=actor)

    assert (updated.status, deleted.status) == (status, status)
    if status == 403:
        message = "Only the deal owner or an admin can edit or delete a deal."
        assert (updated.json()["message"], deleted.json()["message"]) == (message, message)
    assert apiRequestContext.get(f"/api/deals/{dealId}").json()["owner"] == "J. Kim"


def test_admin_can_edit_and_delete_deal_of_another_owner(
    apiRequestContext: APIRequestContext, dealAt: Callable[..., int],
) -> None:
    """관리자는 다른 담당자의 영업기회를 수정하고 삭제할 수 있다"""
    deal = newDeal(owner="J. Kim")
    dealId = dealAt(deal)

    updated = apiRequestContext.put(
        f"/api/deals/{dealId}", data=deal.apiPayload() | {"owner": "S. Lee"} | ADMIN,
    )

    assert updated.status == 200
    assert updated.json()["owner"] == "S. Lee"
    assert apiRequestContext.delete(f"/api/deals/{dealId}", data=ADMIN).status == 204


def test_update_cannot_change_stage(
    apiRequestContext: APIRequestContext, dealAt: Callable[..., int],
) -> None:
    """영업기회 수정으로 단계를 바꿀 수 없고 다른 값도 바뀌지 않는다"""
    deal = newDeal()
    dealId = dealAt(deal, "CLOSED")

    rejected = apiRequestContext.put(
        f"/api/deals/{dealId}", data=deal.apiPayload() | {"stage": "AWARD", "value": 1} | ADMIN,
    )

    assert rejected.status == 400
    assert rejected.json()["message"] == "Stage can only be changed by moving the deal."
    saved = apiRequestContext.get(f"/api/deals/{dealId}").json()
    assert (saved["stageCode"], saved["value"]) == ("CLOSED", deal.value)


def test_move_api_rejects_registration_without_positive_budget(
    apiRequestContext: APIRequestContext, dealAt: Callable[..., int],
) -> None:
    """예산이 0이면 API에서도 Access로 이동할 수 없다"""
    dealId = dealAt(newDeal(value=0))

    moved = moveDeal(apiRequestContext, dealId, "next")

    assert moved.status == 400
    assert moved.json()["message"] == (
        "Registration to Access requires customer information and a budget value."
    )
    saved = apiRequestContext.get(f"/api/deals/{dealId}").json()
    assert (saved["stageCode"], saved["probability"]) == ("REGISTRATION", 10)


@pytest.mark.parametrize(
    ("stage", "previousStage", "probability"),
    [
        ("CLOSED", "AWARD", 75),
        ("AWARD", "GO_NO_GO", 25),
        ("GO_NO_GO", "ACCESS", 45),
        ("ACCESS", "REGISTRATION", 10),
        ("REGISTRATION", "REGISTRATION", 10),
    ],
)
def test_move_back_returns_to_previous_stage(
    apiRequestContext: APIRequestContext,
    dealAt: Callable[..., int],
    stage: str,
    previousStage: str,
    probability: int,
) -> None:
    """{stage}에서 되돌리면 {previousStage}, 확률 {probability}%가 된다"""
    dealId = dealAt(newDeal(owner="J. Kim", probability=99), stage)

    assert moveDeal(apiRequestContext, dealId, "back", user("J. Kim")).status == 200

    saved = apiRequestContext.get(f"/api/deals/{dealId}").json()
    assert (saved["stageCode"], saved["probability"]) == (previousStage, probability)


@pytest.mark.parametrize(
    ("case", "direction", "password", "status"),
    [("비밀번호가 틀리면", "back", "wrong", 401), ("방향이 잘못되면", "sideways", "password", 400)],
    ids=["wrong-password", "unknown-direction"],
)
def test_rejected_move_keeps_stage(
    apiRequestContext: APIRequestContext,
    dealAt: Callable[..., int],
    case: str,
    direction: str,
    password: str,
    status: int,
) -> None:
    """{case} 단계 이동을 거부하고 상태를 유지한다"""
    dealId = dealAt(newDeal(), "ACCESS")

    rejected = moveDeal(
        apiRequestContext, dealId, direction, {"username": "J. Kim", "password": password},
    )

    assert rejected.status == status
    assert apiRequestContext.get(f"/api/deals/{dealId}").json()["stageCode"] == "ACCESS"


@pytest.mark.parametrize(
    ("name", "actor", "status", "stage", "probability"),
    [
        ("담당자", user("J. Kim"), 200, "AWARD", 75),
        ("관리자", ADMIN, 200, "AWARD", 75),
        ("다른 사용자", user("S. Lee"), 403, "CLOSED", 100),
    ],
    ids=["owner", "admin", "other-user"],
)
def test_closed_deal_can_only_be_reopened_by_owner_or_admin(
    apiRequestContext: APIRequestContext,
    dealAt: Callable[..., int],
    name: str,
    actor: dict[str, str],
    status: int,
    stage: str,
    probability: int,
) -> None:
    """종료된 영업기회 되돌리기: {name} → {stage}"""
    dealId = dealAt(newDeal(owner="J. Kim"), "CLOSED")

    moved = moveDeal(apiRequestContext, dealId, "back", actor)

    assert moved.status == status
    if status == 403:
        assert moved.json()["message"] == "Only the deal owner or an admin can reopen a Closed deal."
    saved = apiRequestContext.get(f"/api/deals/{dealId}").json()
    assert (saved["stageCode"], saved["probability"]) == (stage, probability)
