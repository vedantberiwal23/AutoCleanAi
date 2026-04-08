import os
import shutil
import sqlite3
import uuid
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
QUARANTINE_DIR = os.path.join(BASE_DIR, "quarantine")
LOGS_DIR = os.path.join(BASE_DIR, "logs")
DB_PATH = os.path.join(BASE_DIR, "quarantine_registry.db")


def _init_registry():
    os.makedirs(QUARANTINE_DIR, exist_ok=True)
    os.makedirs(LOGS_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS quarantine (
            id TEXT PRIMARY KEY,
            original_path TEXT NOT NULL,
            quarantine_path TEXT NOT NULL,
            filename TEXT NOT NULL,
            size INTEGER,
            category TEXT,
            moved_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


def move_to_quarantine(file_path, category="unknown"):
    _init_registry()

    try:
        file_size = os.path.getsize(file_path)
        filename = os.path.basename(file_path)
        unique_id = uuid.uuid4().hex[:12]
        safe_name = f"{unique_id}_{filename}"
        destination = os.path.join(QUARANTINE_DIR, safe_name)

        shutil.move(file_path, destination)

        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            "INSERT INTO quarantine (id, original_path, quarantine_path, filename, size, category, moved_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (unique_id, file_path, destination, filename, file_size, category, datetime.now().isoformat())
        )
        conn.commit()
        conn.close()

        log_path = os.path.join(LOGS_DIR, "deletion_log.txt")
        with open(log_path, "a") as log:
            log.write(f"{datetime.now()} - Moved: {file_path} -> {destination}\n")

        logger.info(f"Quarantined: {file_path} -> {destination}")
        return {"success": True, "id": unique_id, "destination": destination}

    except (IOError, OSError, PermissionError) as e:
        logger.error(f"Failed to quarantine {file_path}: {e}")
        return {"success": False, "error": str(e)}


def restore_from_quarantine(quarantine_id):
    _init_registry()

    conn = sqlite3.connect(DB_PATH)
    row = conn.execute(
        "SELECT original_path, quarantine_path, filename FROM quarantine WHERE id = ?",
        (quarantine_id,)
    ).fetchone()

    if not row:
        conn.close()
        return {"success": False, "error": "Quarantine entry not found"}

    original_path, quarantine_path, filename = row

    if not os.path.exists(quarantine_path):
        conn.execute("DELETE FROM quarantine WHERE id = ?", (quarantine_id,))
        conn.commit()
        conn.close()
        return {"success": False, "error": "Quarantined file no longer exists"}

    try:
        os.makedirs(os.path.dirname(original_path), exist_ok=True)

        if os.path.exists(original_path):
            base, ext = os.path.splitext(original_path)
            original_path = f"{base}_restored{ext}"

        shutil.move(quarantine_path, original_path)

        conn.execute("DELETE FROM quarantine WHERE id = ?", (quarantine_id,))
        conn.commit()
        conn.close()

        log_path = os.path.join(LOGS_DIR, "deletion_log.txt")
        with open(log_path, "a") as log:
            log.write(f"{datetime.now()} - Restored: {quarantine_path} -> {original_path}\n")

        logger.info(f"Restored: {quarantine_path} -> {original_path}")
        return {"success": True, "restored_to": original_path}

    except (IOError, OSError, PermissionError) as e:
        conn.close()
        logger.error(f"Failed to restore {quarantine_id}: {e}")
        return {"success": False, "error": str(e)}


def list_quarantine():
    _init_registry()
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT id, original_path, quarantine_path, filename, size, category, moved_at FROM quarantine ORDER BY moved_at DESC"
    ).fetchall()
    conn.close()

    return [
        {
            "id": r[0],
            "original_path": r[1],
            "quarantine_path": r[2],
            "filename": r[3],
            "size": r[4],
            "category": r[5],
            "moved_at": r[6],
        }
        for r in rows
    ]


def get_deletion_logs():
    log_path = os.path.join(LOGS_DIR, "deletion_log.txt")
    if not os.path.exists(log_path):
        return []

    logs = []
    try:
        with open(log_path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if line:
                    logs.append(line)
    except (IOError, OSError):
        pass

    return logs
