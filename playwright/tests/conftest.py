import os
from collections.abc import Callable

import pytest
from playwright.sync_api import APIRequestContext, Page, Playwright

from data.deal_api import ADMIN, createDealAt
from data.deal_test_data import DealTestData
from pages.crm_board_page import CrmBoardPage
from pages.deal_dialog import DealDialog
from pages.quote_dialog import QuoteDialog


@pytest.fixture
def baseUrl() -> str:
    return os.environ.get("CRM_BASE_URL", "http://localhost:8081")


@pytest.fixture
def apiRequestContext(
    playwright: Playwright,
    baseUrl: str,
) -> APIRequestContext:
    requestContext = playwright.request.new_context(base_url=baseUrl)
    yield requestContext
    requestContext.dispose()


@pytest.fixture
def dealAt(apiRequestContext: APIRequestContext) -> Callable[..., int]:
    """원하는 단계의 Deal을 만들고 테스트가 끝나면 지운다."""
    dealIds = []

    def create(deal: DealTestData, stage: str = "REGISTRATION") -> int:
        dealIds.append(createDealAt(apiRequestContext, deal, stage))
        return dealIds[-1]

    yield create
    for dealId in dealIds:
        apiRequestContext.delete(f"/api/deals/{dealId}", data=ADMIN)


@pytest.fixture
def crmBoardPage(page: Page, baseUrl: str) -> CrmBoardPage:
    boardPage = CrmBoardPage(page, baseUrl)
    boardPage.open()
    return boardPage


@pytest.fixture
def dealDialog(page: Page) -> DealDialog:
    return DealDialog(page)


@pytest.fixture
def quoteDialog(page: Page) -> QuoteDialog:
    return QuoteDialog(page)
