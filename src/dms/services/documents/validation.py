
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from fastapi import HTTPException, UploadFile, status

from dms.core.config import settings


async def validate_file(file: UploadFile) -> None:
    """
    Validate uploaded document filename, extension, MIME type,
    file size and actual file content.
    """

    # 1. Validate filename
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required.",
        )

    # 2. Validate extension
    extension = Path(file.filename).suffix.lower().lstrip(".")

    allowed_extensions = {
        ext.strip().lower()
        for ext in settings.ALLOWED_EXTENSIONS.split(",")
    }

    if extension not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file extension: {extension}",
        )

    # 3. Validate MIME type
    allowed_mime_types = {
        "pdf": {"application/pdf"},
        "docx": {
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        },
        "txt": {"text/plain"},
    }

    content_type = file.content_type

    if content_type not in allowed_mime_types.get(extension, set()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content type does not match the allowed document types.",
        )

    # 4. Validate file size and read content
    max_size = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    try:
        content = await file.read(max_size + 1)
    finally:
        await file.seek(0)

    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    if len(content) > max_size:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File size exceeds {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    # 5. Validate actual file content
    if extension == "pdf":
        if not content.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid PDF file.",
            )

    elif extension == "docx":
        try:
            with ZipFile(BytesIO(content)) as archive:
                if "word/document.xml" not in archive.namelist():
                    raise ValueError("Missing Word document content.")

        except (BadZipFile, ValueError):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid DOCX file.",
            )

    elif extension == "txt":
        try:
            content.decode("utf-8")
        except UnicodeDecodeError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="TXT file must contain valid UTF-8 text.",
            )
