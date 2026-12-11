"""Bound file reads before parsing uploaded documents."""

from fastapi import HTTPException, UploadFile

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_BATCH_BYTES = 25 * 1024 * 1024
MAX_BATCH_FILES = 20
FILE_TOO_LARGE = {413: {"description": "Tệp tải lên vượt giới hạn dung lượng."}}
BATCH_TOO_LARGE = {413: {"description": "Lô tệp vượt giới hạn số lượng hoặc dung lượng."}}


def read_file(file: UploadFile) -> bytes:
    message = "Mỗi tệp tải lên được tối đa 10 MiB."
    if file.size is not None and file.size > MAX_FILE_BYTES:
        raise HTTPException(413, message)
    content = file.file.read(MAX_FILE_BYTES + 1)
    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(413, message)
    return content


def read_batch(files: list[UploadFile]):
    if len(files) > MAX_BATCH_FILES:
        raise HTTPException(413, "Mỗi lô tải lên được tối đa 20 tệp.")
    total = 0
    for file in files:
        content = read_file(file)
        total += len(content)
        if total > MAX_BATCH_BYTES:
            raise HTTPException(413, "Tổng dung lượng mỗi lô tải lên được tối đa 25 MiB.")
        yield file.filename, content
