from collections.abc import Callable

import pytest
from playwright.sync_api import APIRequestContext

from data.deal_api import moveDeal
from data.deal_test_data import newDeal


def test_deals_api_supports_create_read_update_and_delete(
    apiAs: Callable[[str], APIRequestContext],
) -> None:
    """영업기회를 등록하고 담당자가 조회, 수정, 삭제할 수 있다"""
    deal = newDeal(owner="J. Kim")
    owner = apiAs("J. Kim")
    created = owner.post("/api/deals", data=deal.apiPayload())
    assert created.status == 201
    createdBody = created.json()
    dealId = createdBody["id"]
    assert createdBody["company"] == deal.company
    assert createdBody["stageCode"] == "REGISTRATION"

    retrieved = owner.get(f"/api/deals/{dealId}")
    assert retrieved.status == 200
    assert retrieved.json()["id"] == dealId
    assert retrieved.json()["company"] == deal.company

    updatePayload = deal.apiPayload() | {
        "company": f"{deal.company} Updated",
        "value": 125_000,
        "probability": 20,
    }
    updated = owner.put(f"/api/deals/{dealId}", data=updatePayload)
    assert updated.status == 200
    assert updated.json()["company"] == updatePayload["company"]
    assert updated.json()["value"] == 125_000
    assert updated.json()["probability"] == 20

    deleted = owner.delete(f"/api/deals/{dealId}")
    assert deleted.status == 204
    notFound = owner.get(f"/api/deals/{dealId}")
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


def test_edit_and_delete_require_owner_or_admin(
    apiAs: Callable[[str], APIRequestContext], dealAt: Callable[..., int],
) -> None:
    """다른 사용자는 영업기회를 수정하거나 삭제할 수 없다"""
    deal = newDeal(owner="J. Kim")
    dealId = dealAt(deal)
    other = apiAs("S. Lee")

    updated = other.put(f"/api/deals/{dealId}", data=deal.apiPayload() | {"owner": "S. Lee"})
    deleted = other.delete(f"/api/deals/{dealId}")

    assert (updated.status, deleted.status) == (403, 403)
    message = "Only the deal owner or an admin can edit or delete a deal."
    assert (updated.json()["message"], deleted.json()["message"]) == (message, message)
    assert other.get(f"/api/deals/{dealId}").json()["owner"] == "J. Kim"


def test_admin_can_edit_and_delete_deal_of_another_owner(
    apiRequestContext: APIRequestContext, dealAt: Callable[..., int],
) -> None:
    """관리자는 다른 담당자의 영업기회를 수정하고 삭제할 수 있다"""
    deal = newDeal(owner="J. Kim")
    dealId = dealAt(deal)

    updated = apiRequestContext.put(
        f"/api/deals/{dealId}", data=deal.apiPayload() | {"owner": "S. Lee"},
    )

    assert updated.status == 200
    assert updated.json()["owner"] == "S. Lee"
    assert apiRequestContext.delete(f"/api/deals/{dealId}").status == 204


def test_update_cannot_change_stage(
    apiRequestContext: APIRequestContext, dealAt: Callable[..., int],
) -> None:
    """영업기회 수정으로 단계를 바꿀 수 없고 다른 값도 바뀌지 않는다"""
    deal = newDeal()
    dealId = dealAt(deal, "CLOSED")

    rejected = apiRequestContext.put(
        f"/api/deals/{dealId}", data=deal.apiPayload() | {"stage": "AWARD", "value": 1},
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
    apiAs: Callable[[str], APIRequestContext],
    dealAt: Callable[..., int],
    stage: str,
    previousStage: str,
    probability: int,
) -> None:
    """{stage}에서 되돌리면 {previousStage}, 확률 {probability}%가 된다"""
    dealId = dealAt(newDeal(owner="J. Kim", probability=99), stage)

    assert moveDeal(apiAs("J. Kim"), dealId, "back").status == 200

    saved = apiRequestContext.get(f"/api/deals/{dealId}").json()
    assert (saved["stageCode"], saved["probability"]) == (previousStage, probability)


def test_unknown_direction_keeps_stage(
    apiRequestContext: APIRequestContext, dealAt: Callable[..., int],
) -> None:
    """방향이 잘못되면 단계 이동을 거부하고 상태를 유지한다"""
    dealId = dealAt(newDeal(), "ACCESS")

    assert moveDeal(apiRequestContext, dealId, "sideways").status == 400
    assert apiRequestContext.get(f"/api/deals/{dealId}").json()["stageCode"] == "ACCESS"


@pytest.mark.parametrize(
    ("name", "actor", "owner", "allowed"),
    [
        ("담당 영업사원", "J. Kim", "J. Kim", True),
        ("같은 팀 영업사원", "Y. Jung", "M. Han", True),
        ("다른 팀 영업사원", "Y. Jung", "S. Lee", False),
        ("담당자와 똑같이 팀이 없는 영업사원", "J. Kim", "C. Park", False),
        ("PM", "D. Yoon", "J. Kim", True),
        ("다른 팀 팀장", "S. Lee", "Y. Jung", True),
        ("C레벨", "C. Park", "J. Kim", True),
        ("관리자", "Admin", "J. Kim", True),
    ],
    ids=["owner", "same-team", "other-team", "both-without-team", "pm", "other-team-lead", "c-level", "admin"],
)
def test_move_permission(
    apiRequestContext: APIRequestContext,
    apiAs: Callable[[str], APIRequestContext],
    dealAt: Callable[..., int],
    name: str,
    actor: str,
    owner: str,
    allowed: bool,
) -> None:
    """단계 이동 권한: {name}"""
    dealId = dealAt(newDeal(owner=owner), "ACCESS")

    for direction, stage in (("next", "GO_NO_GO"), ("back", "ACCESS")):
        moved = moveDeal(apiAs(actor), dealId, direction)
        assert moved.status == (200 if allowed else 403)
        if not allowed:
            assert moved.json()["message"] == (
                "Only the owner's team, a PM or above, or an admin can move this deal.")
        saved = apiRequestContext.get(f"/api/deals/{dealId}").json()
        assert saved["stageCode"] == (stage if allowed else "ACCESS")


@pytest.mark.parametrize(
    ("name", "actor", "status", "stage", "probability"),
    [
        ("담당자", "J. Kim", 200, "AWARD", 75),
        ("관리자", "Admin", 200, "AWARD", 75),
        ("다른 사용자", "S. Lee", 403, "CLOSED", 100),
    ],
    ids=["owner", "admin", "other-user"],
)
def test_closed_deal_can_only_be_reopened_by_owner_or_admin(
    apiAs: Callable[[str], APIRequestContext],
    dealAt: Callable[..., int],
    name: str,
    actor: str,
    status: int,
    stage: str,
    probability: int,
) -> None:
    """종료된 영업기회 되돌리기: {name} → {stage}"""
    dealId = dealAt(newDeal(owner="J. Kim"), "CLOSED")

    moved = moveDeal(apiAs(actor), dealId, "back")

    assert moved.status == status
    if status == 403:
        assert moved.json()["message"] == "Only the deal owner or an admin can reopen a Closed deal."
    saved = apiAs(actor).get(f"/api/deals/{dealId}").json()
    assert (saved["stageCode"], saved["probability"]) == (stage, probability)
