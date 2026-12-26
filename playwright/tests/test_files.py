from playwright.sync_api import APIRequestContext, Page, expect

from data import file_samples as files
from data.deal_test_data import newDeal
from pages.crm_board_page import CrmBoardPage


def test_file_upload_download_and_delete(
    page: Page, apiRequestContext: APIRequestContext, crmBoardPage: CrmBoardPage,
) -> None:
    """화면에서 파일을 올리고 받고 지울 수 있으며 거부 이유가 보인다"""
    deal = newDeal()
    assert apiRequestContext.post("/api/deals", data=deal.apiPayload()).status == 201
    crmBoardPage.open()
    crmBoardPage.dealCard("Registration", deal.company).get_by_role("button", name="Files", exact=True).click()
    dialog = page.get_by_role("dialog")
    expect(dialog).to_contain_text("No files yet")

    def upload(name: str, content: bytes) -> None:
        dialog.get_by_label("File to upload").set_input_files(
            {"name": name, "mimeType": "application/octet-stream", "buffer": content})
        dialog.get_by_role("button", name="Upload", exact=True).click()

    upload("run.exe", files.EXE)
    expect(dialog.get_by_role("alert")).to_have_text(
        "Only PDF, CSV, Excel, PowerPoint, and image files can be uploaded.")
    upload("large.pdf", files.PDF.ljust(files.MAX_BYTES + 1, b"\0"))
    expect(dialog.get_by_role("alert")).to_have_text("Files can be up to 10 MB.")

    upload("견적서.pdf", files.PDF)
    row = dialog.get_by_role("article")
    expect(row).to_contain_text("견적서.pdf")
    expect(dialog.get_by_role("alert")).to_be_hidden()
    with page.expect_download() as download:
        row.get_by_role("button", name="Download").click()
    assert download.value.suggested_filename == "견적서.pdf"
    assert download.value.path().read_bytes() == files.PDF

    row.get_by_role("button", name="Delete").click()
    expect(dialog).to_contain_text("No files yet")
