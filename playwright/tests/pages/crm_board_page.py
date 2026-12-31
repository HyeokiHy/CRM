import re
from collections.abc import Callable

from playwright.sync_api import Dialog, Locator, Page, expect


class CrmBoardPage:
    def __init__(self, page: Page, baseUrl: str, cookiesFor: Callable[[str], list]) -> None:
        self.page = page
        self.baseUrl = baseUrl
        self.cookiesFor = cookiesFor

    def open(self) -> None:
        self.page.goto(self.baseUrl, wait_until="domcontentloaded")
        expect(self.newDealButton()).to_be_visible()

    def newDealButton(self) -> Locator:
        return self.page.get_by_role("button", name="New Deal", exact=True)

    def notificationsButton(self) -> Locator:
        # 승인할 견적이 있으면 이름 뒤에 개수가 붙는다.
        return self.page.get_by_role("button", name=re.compile(r"^Notifications( \d+)?$"))

    def stageColumn(self, stageName: str) -> Locator:
        return self.page.locator(".stage-column").filter(
            has=self.page.get_by_role("heading", name=stageName, exact=True),
        )

    def dealCard(self, stageName: str, company: str) -> Locator:
        return self.stageColumn(stageName).locator(".deal-card").filter(
            has=self.page.get_by_role("button", name=company, exact=False),
        )

    def openDeal(self, stageName: str, company: str) -> None:
        self.dealCard(stageName, company).get_by_role("button", name=company, exact=False).click()

    def openQuotes(self, stageName: str, company: str) -> None:
        self.dealCard(stageName, company).get_by_role("button", name="Quotes", exact=True).click()

    def openCloseDeal(self, stageName: str, company: str) -> None:
        self.dealCard(stageName, company).get_by_role("button", name="Close deal", exact=True).click()

    def moveDeal(self, stageName: str, company: str, direction: str) -> None:
        buttonName = "Next" if direction == "next" else "Prev"
        self.dealCard(stageName, company).get_by_role(
            "button", name=buttonName, exact=True,
        ).click()

    def signInAs(self, username: str) -> None:
        """로그인 화면을 거치지 않고 데모 사용자의 세션으로 보드를 연다."""
        self.page.context.clear_cookies()
        self.page.context.add_cookies(self.cookiesFor(username))
        self.open()
        expect(self.currentUser()).to_contain_text(username)

    def currentUser(self) -> Locator:
        return self.page.get_by_role("region", name="Current user")

    def alertAfter(self, action: Callable[[], None]) -> str:
        """action을 실행하고 알림창의 메시지를 돌려준다."""
        messages: list[str] = []

        def accept(dialog: Dialog) -> None:
            messages.append(dialog.message)
            dialog.accept()

        self.page.once("dialog", accept)
        with self.page.expect_event("dialog"):
            action()
        return messages[0]

    def expectDealInStage(self, stageName: str, company: str) -> None:
        expect(self.dealCard(stageName, company)).to_have_count(1)

    def expectDealNotInStage(self, stageName: str, company: str) -> None:
        expect(self.dealCard(stageName, company)).to_have_count(0)
