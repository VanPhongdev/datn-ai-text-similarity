from io import BytesIO

import pytest
from docx import Document

from plagiarism_checker.nlp.file_parser import extract_text_from_uploaded_file


def _build_docx_bytes(paragraphs: list[str], table_rows: list[list[str]] | None = None) -> bytes:
    doc = Document()
    for text in paragraphs:
        doc.add_paragraph(text)
    if table_rows:
        table = doc.add_table(rows=len(table_rows), cols=len(table_rows[0]))
        for r_idx, row in enumerate(table_rows):
            for c_idx, val in enumerate(row):
                table.cell(r_idx, c_idx).text = val
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_extract_txt_utf8():
    content = "Trí tuệ nhân tạo đang phát triển mạnh mẽ."
    extracted = extract_text_from_uploaded_file("sample.txt", content.encode("utf-8-sig"))
    assert extracted == content


def test_extract_docx_paragraphs_and_table():
    raw = _build_docx_bytes(
        ["Đoạn văn thứ nhất về học máy."],
        table_rows=[["Cột 1", "Cột 2"]],
    )
    extracted = extract_text_from_uploaded_file("report.docx", raw)
    assert "Đoạn văn thứ nhất về học máy." in extracted
    assert "Cột 1 Cột 2" in extracted


def test_extract_unsupported_extension():
    with pytest.raises(ValueError):
        extract_text_from_uploaded_file("file.pdf", b"dummy")


def test_extract_empty_file_raises():
    with pytest.raises(ValueError):
        extract_text_from_uploaded_file("empty.txt", b"   ")


def test_extract_corrupt_docx_raises():
    with pytest.raises(ValueError):
        extract_text_from_uploaded_file("broken.docx", b"not-a-zip-docx")
