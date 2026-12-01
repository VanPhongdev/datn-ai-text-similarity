"""Đọc nội dung văn bản từ tệp tải lên (.txt, .docx)."""

from io import BytesIO
from pathlib import Path

from docx import Document


SUPPORTED_EXTENSIONS = (".txt", ".docx")


def _decode_text_bytes(file_bytes: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-16", "cp1258", "latin-1"):
        try:
            return file_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("Không thể giải mã nội dung tệp văn bản.")


def _extract_docx_text(file_bytes: bytes) -> str:
    try:
        document = Document(BytesIO(file_bytes))
    except Exception as error:
        raise ValueError(f"Tệp .docx không hợp lệ hoặc bị hỏng: {error}") from error

    parts = [p.text.strip() for p in document.paragraphs if p.text and p.text.strip()]
    for table in document.tables:
        for row in table.rows:
            row_cells = [
                cell.text.strip()
                for cell in row.cells
                if cell.text and cell.text.strip()
            ]
            if row_cells:
                parts.append(" ".join(row_cells))

    return "\n".join(parts)


def extract_text_from_uploaded_file(file_name: str, file_bytes: bytes) -> str:
    """Trích xuất văn bản thuần từ tệp .txt hoặc .docx được tải lên."""
    if not file_name or not isinstance(file_name, str):
        raise ValueError("Tên tệp không hợp lệ.")
    if not isinstance(file_bytes, (bytes, bytearray)) or len(file_bytes) == 0:
        raise ValueError("Tệp tải lên đang bị rỗng.")

    extension = Path(file_name).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Định dạng '{extension}' chưa được hỗ trợ. "
            f"Chỉ hỗ trợ: {', '.join(SUPPORTED_EXTENSIONS)}"
        )

    raw_bytes = bytes(file_bytes)
    if extension == ".txt":
        text = _decode_text_bytes(raw_bytes)
    else:
        text = _extract_docx_text(raw_bytes)

    if not text.strip():
        raise ValueError("Tệp tải lên không chứa nội dung văn bản.")

    return text
