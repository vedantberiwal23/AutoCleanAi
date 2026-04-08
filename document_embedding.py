from sentence_transformers import SentenceTransformer
from docx import Document
from PyPDF2 import PdfReader
import logging

logger = logging.getLogger(__name__)

model = SentenceTransformer('all-MiniLM-L6-v2')


def extract_text_from_txt(file_path):
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            return f.read()
    except (IOError, OSError) as e:
        logger.warning(f"Cannot read text file {file_path}: {e}")
        return None


def extract_text_from_docx(file_path):
    try:
        doc = Document(file_path)
        full_text = []
        for para in doc.paragraphs:
            full_text.append(para.text)
        return "\n".join(full_text)
    except (IOError, OSError, ValueError, KeyError) as e:
        logger.warning(f"Cannot read docx file {file_path}: {e}")
        return None


def extract_text_from_pdf(file_path):
    try:
        reader = PdfReader(file_path)
        text = ""
        for page in reader.pages:
            text += page.extract_text() or ""
        return text
    except (IOError, OSError, ValueError) as e:
        logger.warning(f"Cannot read PDF file {file_path}: {e}")
        return None


def get_document_embedding(file_path):

    text = None

    if file_path.lower().endswith('.txt'):
        text = extract_text_from_txt(file_path)

    elif file_path.lower().endswith('.docx'):
        text = extract_text_from_docx(file_path)

    elif file_path.lower().endswith('.pdf'):
        text = extract_text_from_pdf(file_path)

    if text is None:
        return None

    text = str(text).strip()

    if len(text) == 0:
        return None

    text = text[:10000]

    try:
        embedding = model.encode(text)
        return embedding
    except Exception as e:
        logger.warning(f"Cannot encode document {file_path}: {e}")
        return None
