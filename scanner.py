import os
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

SKIP_FOLDERS = {"quarantine", "__pycache__", ".git", "node_modules", "$recycle.bin", "system volume information"}

FILE_CATEGORIES = {
    "image": {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".svg", ".ico", ".tiff", ".tif", ".heic", ".raw"},
    "document": {".txt", ".pdf", ".docx", ".doc", ".xlsx", ".xls", ".pptx", ".ppt", ".csv", ".rtf", ".odt", ".md"},
    "audio": {".mp3", ".wav", ".flac", ".aac", ".ogg", ".wma", ".m4a", ".opus"},
    "video": {".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm", ".m4v", ".3gp"},
    "archive": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz"},
    "code": {".py", ".js", ".ts", ".html", ".css", ".java", ".c", ".cpp", ".h", ".go", ".rs", ".rb", ".php"},
}


def get_file_category(ext):
    ext = ext.lower()
    for category, extensions in FILE_CATEGORIES.items():
        if ext in extensions:
            return category
    return "other"


def scan_folder(folder_path):
    file_list = []

    if not os.path.isdir(folder_path):
        logger.error(f"Not a valid directory: {folder_path}")
        return file_list

    for root, dirs, files in os.walk(folder_path):
        dirs[:] = [d for d in dirs if d.lower() not in SKIP_FOLDERS and not d.startswith(".")]

        for file in files:
            try:
                full_path = os.path.join(root, file)
                stat = os.stat(full_path)
                ext = os.path.splitext(file)[1].lower()

                file_list.append({
                    "path": full_path,
                    "name": file,
                    "size": stat.st_size,
                    "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                    "extension": ext,
                    "category": get_file_category(ext),
                })
            except (OSError, PermissionError) as e:
                logger.warning(f"Cannot access file {file}: {e}")

    return file_list
