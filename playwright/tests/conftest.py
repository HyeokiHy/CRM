import os
from collections.abc import Callable

import pytest
from playwright.sync_api import APIRequestContext, Page, Playwright

from data.deal_api import createDealAt
from data.deal_test_data import DealTestData
from data.session import openSession
from pages.close_dialog import CloseDialog
from pages.crm_board_page import CrmBoardPage
from pages.deal_dialog import DealDialog
from pages.quote_dialog import QuoteDialog


@pytest.fixture(scope="session")
def baseUrl() -> str:
    return os.environ.get("CRM_BASE_URL", "http://localhost:8081")


@pytest.fixture(scope="session")
def apiAs(playwright: Playwright, baseUrl: str) -> Callable[[str], APIRequestContext]:
    """데모 사용자로 로그인한 API 클라이언트. 로그인은 사용자마다 한 번만 한다."""
    sessions: dict[str, APIRequestContext] = {}

    def get(username: str) -> APIRequestContext:
        if username not in sessions:
            sessions[username] = openSession(playwright, baseUrl, username)
        return sessions[username]

    yield get
    for session in sessions.values():
        session.dispose()


@pytest.fixture
def apiRequestContext(apiAs: Callable[[str], APIRequestContext]) -> APIRequestContext:
    """관리자로 로그인한 API 클라이언트."""
    return apiAs("Admin")


@pytest.fixture
def anonymousApi(playwright: Playwright, baseUrl: str) -> APIRequestContext:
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
        apiRequestContext.delete(f"/api/deals/{dealId}")


@pytest.fixture
def crmBoardPage(page: Page, baseUrl: str, apiAs: Callable[[str], APIRequestContext]) -> CrmBoardPage:
    """관리자로 로그인한 보드."""
    boardPage = CrmBoardPage(page, baseUrl, lambda username: apiAs(username).storage_state()["cookies"])
    boardPage.signInAs("Admin")
    return boardPage


@pytest.fixture
def dealDialog(page: Page) -> DealDialog:
    return DealDialog(page)


@pytest.fixture
def closeDialog(page: Page) -> CloseDialog:
    return CloseDialog(page)


@pytest.fixture
def quoteDialog(page: Page) -> QuoteDialog:
    return QuoteDialog(page)
