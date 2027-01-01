from playwright.sync_api import Locator, Page, expect


class CloseDialog:
    def __init__(self, page: Page) -> None:
        self.dialog = page.get_by_role("dialog")

    def expectOpen(self) -> None:
        expect(self.dialog).to_be_visible()

    def expectClosed(self) -> None:
        expect(self.dialog).not_to_be_visible()

    def outcome(self, name: str) -> Locator:
        return self.dialog.get_by_role("radio", name=name, exact=True)

    def lossReason(self) -> Locator:
        return self.dialog.get_by_role("combobox", name="Loss reason", exact=True)

    def submit(self) -> None:
        self.dialog.get_by_role("button", name="Close deal", exact=True).click()

    def error(self) -> Locator:
        return self.dialog.get_by_role("alert")
