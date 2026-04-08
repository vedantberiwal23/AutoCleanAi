import hashlib
import logging

logger = logging.getLogger(__name__)


def get_file_hash(file_path):
    hasher = hashlib.sha256()

    try:
        with open(file_path, 'rb') as f:
            while chunk := f.read(8192):
                hasher.update(chunk)
        return hasher.hexdigest()
    except (IOError, OSError, PermissionError) as e:
        logger.warning(f"Cannot hash file {file_path}: {e}")
        return None
