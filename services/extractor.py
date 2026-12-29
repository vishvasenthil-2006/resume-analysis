import os
import uuid
import docx
import pdfplumber
from werkzeug.utils import secure_filename
from config import Config


def allowed_file(filename):
    """Return True if filename has an allowed .pdf or .docx extension."""
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in Config.ALLOWED_EXTENSIONS


def extract_text_from_pdf(filepath):
    """Extract readable text from all pages of a PDF file using pdfplumber."""
    pages_text = []
    with pdfplumber.open(filepath) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                pages_text.append(text.strip())
    return "\n".join(pages_text).strip()


def extract_text_from_docx(filepath):
    """Extract text from paragraphs and tables of a DOCX file using python-docx."""
    doc = docx.Document(filepath)
    parts = []

    for para in doc.paragraphs:
        if para.text and para.text.strip():
            parts.append(para.text.strip())

    for table in doc.tables:
        for row in table.rows:
            row_cells = [cell.text.strip() for cell in row.cells if cell.text and cell.text.strip()]
            if row_cells:
                parts.append(" | ".join(row_cells))

    return "\n".join(parts).strip()


def save_and_extract_resume(file_storage, upload_folder):
    """
    Validate an uploaded PDF/DOCX file, save it with a random filename,
    extract text, and delete the file if no readable text is found.
    Returns (original_filename, stored_filename, file_type, extracted_text).
    """
    if not file_storage or not file_storage.filename:
        raise ValueError("Please select a resume file to upload.")

    original_filename = secure_filename(file_storage.filename)
    if not allowed_file(original_filename):
        raise ValueError("Only PDF (.pdf) and Word (.docx) files are allowed.")

    # Check file size (max 5 MB)
    file_storage.seek(0, os.SEEK_END)
    file_size = file_storage.tell()
    file_storage.seek(0)
    if file_size == 0:
        raise ValueError("The uploaded file is empty.")
    if file_size > Config.MAX_CONTENT_LENGTH:
        raise ValueError("File size exceeds the 5 MB limit.")

    ext = original_filename.rsplit(".", 1)[1].lower()
    stored_filename = f"{uuid.uuid4().hex}.{ext}"
    os.makedirs(upload_folder, exist_ok=True)
    save_path = os.path.join(upload_folder, stored_filename)
    file_storage.save(save_path)

    try:
        if ext == "pdf":
            extracted_text = extract_text_from_pdf(save_path)
        else:
            extracted_text = extract_text_from_docx(save_path)
    except Exception as exc:
        if os.path.exists(save_path):
            os.remove(save_path)
        raise ValueError(f"Could not read the uploaded file: {exc}")

    if not extracted_text or not extracted_text.strip():
        if os.path.exists(save_path):
            os.remove(save_path)
        raise ValueError(
            "No readable text was found in this file (it may be scanned or image-only). "
            "Please upload a text-based PDF or DOCX."
        )

    return original_filename, stored_filename, ext, extracted_text
