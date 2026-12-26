"""형식을 알아볼 수 있는 최소한의 내용만 담은 예시 파일."""
import io
import zipfile


def office(*names: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in names:
            archive.writestr(name, "<xml/>")
    return buffer.getvalue()


def oldOffice(stream: str) -> bytes:
    return bytes.fromhex("d0cf11e0a1b11ae1") + bytes(504) + f"{stream}\0".encode("utf-16-le")


PDF = b"%PDF-1.7\n%%EOF\n"
CSV = "품목,수량\n인버터,10\n".encode()
XLSX = office("[Content_Types].xml", "xl/workbook.xml")
XLSM = office("[Content_Types].xml", "xl/workbook.xml", "xl/vbaProject.bin")
PPTX = office("[Content_Types].xml", "ppt/presentation.xml")
XLS = oldOffice("Workbook")
PPT = oldOffice("PowerPoint Document")
DOC = oldOffice("WordDocument")
JPEG = bytes.fromhex("ffd8ffe000104a464946")
PNG = b"\x89PNG\r\n\x1a\n" + bytes(8)
GIF = b"GIF89a" + bytes(8)
WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 "
EXE = b"MZ\x90\x00\x03\x00\x00\x00"
MAX_BYTES = 10 * 1024 * 1024
