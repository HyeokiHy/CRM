from playwright.sync_api import APIRequestContext


def historyOf(api: APIRequestContext, dealId: int) -> list[dict]:
    """이 Deal의 이력. 최신순이다."""
    response = api.get(f"/api/history?dealId={dealId}")
    assert response.status == 200, response.text()
    return response.json()["items"]


def historyAbout(api: APIRequestContext, *subjects: str) -> list[dict]:
    """전체 이력 중 이 고객사나 사용자의 것. 테스트가 막 만든 이력이므로 최근 50건에서 찾는다."""
    response = api.get("/api/history")
    assert response.status == 200, response.text()
    return [item for item in response.json()["items"] if item["subject"] in subjects]


def changesOf(item: dict) -> dict[str, tuple[str | None, str | None]]:
    return {change["field"]: (change["before"], change["after"]) for change in item["changes"]}
