import os
import sys
import json
import logging
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

# Add current directory to path for local imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from scanner import scan_folder
from exact_duplicates import find_exact_duplicates
from embedding import get_image_embedding
from document_embedding import get_document_embedding
from clustering import cluster_embeddings
from similarity import calculate_similarity
from decision_engine import select_best_file
from deletion_manager import move_to_quarantine, restore_from_quarantine, list_quarantine, get_deletion_logs
from llm import generate_response

import numpy as np

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

app = Flask(__name__, static_folder="static", static_url_path="")
CORS(app)

# In-memory cache for last scan results
scan_cache = {
    "files": [],
    "folder": "",
    "duplicates": {
        "exact": [],
        "near_images": [],
        "near_documents": []
    }
}

chat_history = []


def format_size(size_bytes):
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} PB"


# ─── SERVE UI ──────────────────────────────────────────

@app.route("/")
def serve_ui():
    return send_from_directory(app.static_folder, "index.html")


# ─── SCAN ──────────────────────────────────────────────

@app.route("/api/scan", methods=["POST"])
def api_scan():
    data = request.get_json()
    folder = data.get("folder", "")

    if not folder or not os.path.isdir(folder):
        return jsonify({"error": "Invalid folder path"}), 400

    files = scan_folder(folder)

    scan_cache["files"] = files
    scan_cache["folder"] = folder
    scan_cache["duplicates"] = {"exact": [], "near_images": [], "near_documents": []}

    # Compute stats
    total_size = sum(f["size"] for f in files)
    categories = {}
    for f in files:
        cat = f["category"]
        categories.setdefault(cat, {"count": 0, "size": 0})
        categories[cat]["count"] += 1
        categories[cat]["size"] += f["size"]

    return jsonify({
        "total_files": len(files),
        "total_size": total_size,
        "total_size_formatted": format_size(total_size),
        "categories": categories,
        "files": files[:500]  # Limit response size
    })


# ─── DUPLICATES ────────────────────────────────────────

@app.route("/api/duplicates", methods=["POST"])
def api_duplicates():
    files = scan_cache.get("files", [])

    if not files:
        return jsonify({"error": "No scan results. Please scan a folder first."}), 400

    result = {
        "exact": [],
        "near_images": [],
        "near_documents": []
    }

    # 1. Exact duplicates
    exact_groups = find_exact_duplicates(files)
    for group in exact_groups:
        group_info = []
        for fp in group:
            try:
                stat = os.stat(fp)
                group_info.append({
                    "path": fp,
                    "name": os.path.basename(fp),
                    "size": stat.st_size,
                    "size_formatted": format_size(stat.st_size)
                })
            except OSError:
                group_info.append({"path": fp, "name": os.path.basename(fp), "size": 0, "size_formatted": "0 B"})

        best = select_best_file(group)
        result["exact"].append({
            "files": group_info,
            "best": best,
            "similarity": 100.0,
            "potential_savings": format_size(sum(f["size"] for f in group_info) - max(f["size"] for f in group_info))
        })

    # 2. Near-duplicate images
    image_files = [f for f in files if f["category"] == "image"]
    image_paths = [f["path"] for f in image_files]

    image_embeddings = []
    valid_image_paths = []

    for path in image_paths:
        emb = get_image_embedding(path)
        if emb is not None:
            image_embeddings.append(emb)
            valid_image_paths.append(path)

    if len(image_embeddings) >= 2:
        emb_array = np.array(image_embeddings)
        clusters = cluster_embeddings(valid_image_paths, emb_array)

        for cluster in clusters.values():
            paths = [item[0] for item in cluster]
            emb_list = [item[1] for item in cluster]

            pairs = []
            for i in range(len(paths)):
                for j in range(i + 1, len(paths)):
                    sim = calculate_similarity(emb_list[i], emb_list[j])
                    pairs.append({
                        "file1": os.path.basename(paths[i]),
                        "file2": os.path.basename(paths[j]),
                        "similarity": round(sim, 2)
                    })

            cluster_files = []
            for p in paths:
                try:
                    stat = os.stat(p)
                    cluster_files.append({"path": p, "name": os.path.basename(p), "size": stat.st_size, "size_formatted": format_size(stat.st_size)})
                except OSError:
                    cluster_files.append({"path": p, "name": os.path.basename(p), "size": 0, "size_formatted": "0 B"})

            best = select_best_file(paths)
            avg_sim = sum(p["similarity"] for p in pairs) / len(pairs) if pairs else 0

            result["near_images"].append({
                "files": cluster_files,
                "best": best,
                "similarity": round(avg_sim, 2),
                "pairs": pairs,
                "potential_savings": format_size(sum(f["size"] for f in cluster_files) - max(f["size"] for f in cluster_files))
            })

    # 3. Near-duplicate documents
    doc_files = [f for f in files if f["category"] == "document"]
    doc_paths = [f["path"] for f in doc_files]

    doc_embeddings = []
    valid_doc_paths = []

    for path in doc_paths:
        emb = get_document_embedding(path)
        if emb is not None:
            doc_embeddings.append(emb)
            valid_doc_paths.append(path)

    if len(doc_embeddings) >= 2:
        emb_array = np.array(doc_embeddings)
        clusters = cluster_embeddings(valid_doc_paths, emb_array)

        for cluster in clusters.values():
            paths = [item[0] for item in cluster]
            emb_list = [item[1] for item in cluster]

            pairs = []
            for i in range(len(paths)):
                for j in range(i + 1, len(paths)):
                    sim = calculate_similarity(emb_list[i], emb_list[j])
                    pairs.append({
                        "file1": os.path.basename(paths[i]),
                        "file2": os.path.basename(paths[j]),
                        "similarity": round(sim, 2)
                    })

            cluster_files = []
            for p in paths:
                try:
                    stat = os.stat(p)
                    cluster_files.append({"path": p, "name": os.path.basename(p), "size": stat.st_size, "size_formatted": format_size(stat.st_size)})
                except OSError:
                    cluster_files.append({"path": p, "name": os.path.basename(p), "size": 0, "size_formatted": "0 B"})

            best = select_best_file(paths)
            avg_sim = sum(p["similarity"] for p in pairs) / len(pairs) if pairs else 0

            result["near_documents"].append({
                "files": cluster_files,
                "best": best,
                "similarity": round(avg_sim, 2),
                "pairs": pairs,
                "potential_savings": format_size(sum(f["size"] for f in cluster_files) - max(f["size"] for f in cluster_files))
            })

    scan_cache["duplicates"] = result

    total_groups = len(result["exact"]) + len(result["near_images"]) + len(result["near_documents"])
    return jsonify({
        "total_groups": total_groups,
        "exact_count": len(result["exact"]),
        "near_image_count": len(result["near_images"]),
        "near_document_count": len(result["near_documents"]),
        **result
    })


# ─── DELETE ────────────────────────────────────────────

@app.route("/api/delete", methods=["POST"])
def api_delete():
    data = request.get_json()
    file_paths = data.get("files", [])

    if not file_paths:
        return jsonify({"error": "No files specified"}), 400

    results = []
    for fp in file_paths:
        # Determine category from scan cache
        category = "unknown"
        for f in scan_cache.get("files", []):
            if f["path"] == fp:
                category = f["category"]
                break
        result = move_to_quarantine(fp, category=category)
        results.append({"file": fp, **result})

    # Remove deleted files from scan cache
    deleted_paths = {r["file"] for r in results if r.get("success")}
    scan_cache["files"] = [f for f in scan_cache["files"] if f["path"] not in deleted_paths]

    return jsonify({"results": results})


# ─── RESTORE ───────────────────────────────────────────

@app.route("/api/restore", methods=["POST"])
def api_restore():
    data = request.get_json()
    quarantine_ids = data.get("ids", [])

    if not quarantine_ids:
        return jsonify({"error": "No quarantine IDs specified"}), 400

    results = []
    for qid in quarantine_ids:
        result = restore_from_quarantine(qid)
        results.append({"id": qid, **result})

    return jsonify({"results": results})


# ─── QUARANTINE ────────────────────────────────────────

@app.route("/api/quarantine", methods=["GET"])
def api_quarantine():
    items = list_quarantine()
    total_size = sum(q.get("size", 0) or 0 for q in items)
    return jsonify({
        "items": items,
        "total_count": len(items),
        "total_size": total_size,
        "total_size_formatted": format_size(total_size)
    })


# ─── LOGS ──────────────────────────────────────────────

@app.route("/api/logs", methods=["GET"])
def api_logs():
    logs = get_deletion_logs()
    return jsonify({"logs": logs, "total": len(logs)})


# ─── STORAGE STATS ─────────────────────────────────────

@app.route("/api/storage-stats", methods=["POST"])
def api_storage_stats():
    data = request.get_json()
    folder = data.get("folder", "")

    if not folder or not os.path.isdir(folder):
        return jsonify({"error": "Invalid folder path"}), 400

    files = scan_cache.get("files", [])
    if not files or scan_cache.get("folder") != folder:
        files = scan_folder(folder)

    total_size = sum(f["size"] for f in files)
    categories = {}
    for f in files:
        cat = f["category"]
        categories.setdefault(cat, {"count": 0, "size": 0, "size_formatted": ""})
        categories[cat]["count"] += 1
        categories[cat]["size"] += f["size"]

    for cat in categories:
        categories[cat]["size_formatted"] = format_size(categories[cat]["size"])

    largest_files = sorted(files, key=lambda x: x["size"], reverse=True)[:10]
    for f in largest_files:
        f["size_formatted"] = format_size(f["size"])

    return jsonify({
        "folder": folder,
        "total_files": len(files),
        "total_size": total_size,
        "total_size_formatted": format_size(total_size),
        "categories": categories,
        "largest_files": largest_files
    })


# ─── AI CHAT ──────────────────────────────────────────

@app.route("/api/chat", methods=["POST"])
def api_chat():
    data = request.get_json()
    user_message = data.get("message", "")

    if not user_message:
        return jsonify({"error": "No message provided"}), 400

    # Build context for the AI
    context = {
        "scanned_folder": scan_cache.get("folder", ""),
        "total_files": len(scan_cache.get("files", [])),
        "duplicates_summary": {
            "exact_groups": len(scan_cache.get("duplicates", {}).get("exact", [])),
            "near_image_groups": len(scan_cache.get("duplicates", {}).get("near_images", [])),
            "near_doc_groups": len(scan_cache.get("duplicates", {}).get("near_documents", [])),
        },
        "quarantine_count": len(list_quarantine()),
    }

    # Add file summary by category
    files = scan_cache.get("files", [])
    if files:
        categories = {}
        total_size = 0
        for f in files:
            cat = f["category"]
            categories.setdefault(cat, {"count": 0, "size": 0})
            categories[cat]["count"] += 1
            categories[cat]["size"] += f["size"]
            total_size += f["size"]
        context["total_size_formatted"] = format_size(total_size)
        context["file_categories"] = {k: {"count": v["count"], "size": format_size(v["size"])} for k, v in categories.items()}

    # Add duplicate details for context
    dupes = scan_cache.get("duplicates", {})
    if dupes.get("exact"):
        context["exact_duplicate_details"] = [
            {
                "files": [f["name"] for f in g["files"]],
                "similarity": g["similarity"],
                "savings": g["potential_savings"]
            }
            for g in dupes["exact"][:10]  # Limit context size
        ]

    # Add recent chat history
    context["recent_chat"] = chat_history[-6:] if chat_history else []

    # Get AI response
    ai_result = generate_response(user_message, context=context)

    # Store in history
    chat_history.append({"role": "user", "content": user_message})
    chat_history.append({"role": "assistant", "content": ai_result["message"]})

    # Keep history manageable
    if len(chat_history) > 50:
        chat_history[:] = chat_history[-30:]

    # Execute action if present
    action_result = None
    action = ai_result.get("action")

    if action:
        action_type = action.get("type", "")

        if action_type == "delete":
            files_to_delete = action.get("files", [])
            if files_to_delete:
                results = []
                for fp in files_to_delete:
                    category = "unknown"
                    for f in scan_cache.get("files", []):
                        if f["path"] == fp:
                            category = f["category"]
                            break
                    r = move_to_quarantine(fp, category=category)
                    results.append({"file": fp, **r})
                deleted_paths = {r["file"] for r in results if r.get("success")}
                scan_cache["files"] = [f for f in scan_cache["files"] if f["path"] not in deleted_paths]
                action_result = {"type": "delete", "results": results}

        elif action_type == "restore":
            ids_to_restore = action.get("ids", [])
            if ids_to_restore:
                results = []
                for qid in ids_to_restore:
                    r = restore_from_quarantine(qid)
                    results.append({"id": qid, **r})
                action_result = {"type": "restore", "results": results}

        elif action_type == "scan":
            folder = action.get("folder", "")
            if folder and os.path.isdir(folder):
                scanned = scan_folder(folder)
                scan_cache["files"] = scanned
                scan_cache["folder"] = folder
                scan_cache["duplicates"] = {"exact": [], "near_images": [], "near_documents": []}
                action_result = {"type": "scan", "total_files": len(scanned), "folder": folder}

        elif action_type == "find_duplicates":
            # Trigger duplicate detection
            action_result = {"type": "find_duplicates", "message": "Duplicate detection triggered via UI"}

    return jsonify({
        "message": ai_result["message"],
        "action": action,
        "action_result": action_result
    })


if __name__ == "__main__":
    print("\n" + "=" * 50)
    print("  AutoClean AI — Storage Intelligence Agent")
    print("=" * 50)
    print(f"  UI: http://localhost:5000")
    print(f"  API: http://localhost:5000/api/")

    if not os.environ.get("GEMINI_API_KEY"):
        print("\n  ⚠ GEMINI_API_KEY not set. AI chat will be limited.")
        print("  Get a free key: https://aistudio.google.com/apikey")
        print("  Set it: set GEMINI_API_KEY=your_key_here")

    print("=" * 50 + "\n")

    app.run(host="0.0.0.0", port=5000, debug=True)
