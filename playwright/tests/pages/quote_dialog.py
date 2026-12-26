from playwright.sync_api import Locator, Page, expect


class QuoteDialog:
    def __init__(self, page: Page) -> None:
        self.dialog = page.get_by_role("dialog")

    def button(self, name: str) -> Locator:
        return self.dialog.get_by_role("button", name=name, exact=True)

    def product(self) -> Locator:
        return self.dialog.get_by_role("combobox", name="Product", exact=True)

    def close(self) -> None:
        self.button("Close").click()
        expect(self.dialog).not_to_be_visible()

    def expectReady(self) -> None:
        expect(self.product()).to_have_count(1)

    def fillLine(self, index: int, productLabel: str, quantity: int) -> None:
        self.product().nth(index).select_option(label=productLabel)
        self.dialog.get_by_label("Quantity", exact=True).nth(index).fill(str(quantity))

    def previewTotal(self) -> Locator:
        return self.dialog.locator("#quotePreviewTotal")

    def quote(self) -> Locator:
        return self.dialog.get_by_role("article")

    def status(self) -> Locator:
        return self.quote().locator(".quote-status")

    def approvalKey(self, family: str) -> Locator:
        return self.dialog.get_by_label(f"{family} approval key", exact=True)

    def error(self) -> Locator:
        return self.dialog.get_by_role("alert")
