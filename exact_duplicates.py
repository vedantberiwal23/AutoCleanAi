import os
import logging
from hashing import get_file_hash

logger = logging.getLogger(__name__)


def find_exact_duplicates(file_list):
    """Find exact duplicate files using size pre-filter + SHA-256 hashing.
    Accepts either a list of path strings or a list of file-info dicts with 'path' key.
    """
    size_map = {}
    hash_map = {}
    duplicates = []

    for item in file_list:
        file_path = item["path"] if isinstance(item, dict) else item
        try:
            size = os.path.getsize(file_path)
            size_map.setdefault(size, []).append(file_path)
        except (OSError, PermissionError) as e:
            logger.warning(f"Cannot stat file {file_path}: {e}")

    for files in size_map.values():
        if len(files) < 2:
            continue

        for file in files:
            file_hash = get_file_hash(file)
            if file_hash is None:
                continue
            hash_map.setdefault(file_hash, []).append(file)

    for files in hash_map.values():
        if len(files) > 1:
            duplicates.append(files)

    return duplicates
