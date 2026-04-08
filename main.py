from scanner import scan_folder
from exact_duplicates import find_exact_duplicates
from embedding import get_image_embedding
from document_embedding import get_document_embedding
from clustering import cluster_embeddings
from similarity import calculate_similarity
from decision_engine import select_best_file
from deletion_manager import move_to_quarantine

import numpy as np


folders_to_scan = [
    r"C:\Users\Beriwal\Documents\testttttt"
]


def ask_yes_no(question):
    while True:
        choice = input(question).strip().lower()
        if choice in ["yes", "no"]:
            return choice
        else:
            print("Please type 'yes' or 'no'.")


def run_cleanup():

    print("\n==============================")
    print(" AI Duplicate Detection System")
    print("==============================\n")

    all_files = []

    # ----------------------------
    # SCAN
    # ----------------------------
    for folder in folders_to_scan:
        print(f"Scanning: {folder}")
        files = scan_folder(folder)
        all_files.extend(files)

    if not all_files:
        print("No supported files found.")
        return

    # ==================================================
    # 1️⃣ EXACT DUPLICATES (NOW ASKS USER)
    # ==================================================
    print("\nChecking exact duplicates (SHA-256)...")

    exact_duplicates = find_exact_duplicates(all_files)

    for group in exact_duplicates:
        best = select_best_file(group)

        print("\nExact Duplicate Group Found:")
        for file in group:
            print("   ", file)
        print("Similarity: 100.00%")

        choice = ask_yes_no(
            "Do you want to delete extra exact copies and keep only one? (yes/no): "
        )

        if choice == "yes":
            for file in group:
                if file != best:
                    move_to_quarantine(file)
            print("Exact duplicate copies removed.\n")
        else:
            print("All exact duplicates kept.\n")

    # Re-scan after exact duplicate handling
    all_files = []
    for folder in folders_to_scan:
        files = scan_folder(folder)
        all_files.extend(files)

    # ==================================================
    # 2️⃣ IMAGE NEAR DUPLICATES
    # ==================================================
    print("\nProcessing image files...")

    image_files = [
        f for f in all_files
        if f.lower().endswith(('.png', '.jpg', '.jpeg'))
    ]

    image_embeddings = []
    valid_image_files = []

    for file in image_files:
        emb = get_image_embedding(file)
        if emb is not None:
            image_embeddings.append(emb)
            valid_image_files.append(file)

    if len(image_embeddings) >= 2:
        image_embeddings = np.array(image_embeddings)
        image_clusters = cluster_embeddings(valid_image_files, image_embeddings)

        for cluster in image_clusters.values():
            paths = [item[0] for item in cluster]
            emb_list = [item[1] for item in cluster]

            print("\nNear-Duplicate Image Cluster Found:")

            for i in range(len(paths)):
                for j in range(i + 1, len(paths)):
                    similarity = calculate_similarity(
                        emb_list[i],
                        emb_list[j]
                    )
                    print(f"{paths[i]} <-> {paths[j]} : {similarity:.2f}% similar")

            choice = ask_yes_no(
                "Do you want to delete the similar image and keep only one? (yes/no): "
            )

            if choice == "yes":
                best = select_best_file(paths)
                for file in paths:
                    if file != best:
                        move_to_quarantine(file)
                print("Similar image removed.\n")
            else:
                print("Both images kept.\n")

    # ==================================================
    # 3️⃣ DOCUMENT NEAR DUPLICATES
    # ==================================================
    print("\nProcessing document files...")

    document_files = [
        f for f in all_files
        if f.lower().endswith(('.txt', '.pdf', '.docx'))
    ]

    doc_embeddings = []
    valid_doc_files = []

    for file in document_files:
        emb = get_document_embedding(file)
        if emb is not None:
            doc_embeddings.append(emb)
            valid_doc_files.append(file)

    if len(doc_embeddings) >= 2:
        doc_embeddings = np.array(doc_embeddings)
        doc_clusters = cluster_embeddings(valid_doc_files, doc_embeddings)

        for cluster in doc_clusters.values():
            paths = [item[0] for item in cluster]
            emb_list = [item[1] for item in cluster]

            print("\nNear-Duplicate Document Cluster Found:")

            for i in range(len(paths)):
                for j in range(i + 1, len(paths)):
                    similarity = calculate_similarity(
                        emb_list[i],
                        emb_list[j]
                    )
                    print(f"{paths[i]} <-> {paths[j]} : {similarity:.2f}% similar")

            choice = ask_yes_no(
                "Do you want to delete the similar document and keep only one? (yes/no): "
            )

            if choice == "yes":
                best = select_best_file(paths)
                for file in paths:
                    if file != best:
                        move_to_quarantine(file)
                print("Similar document removed.\n")
            else:
                print("Both documents kept.\n")

    print("Cleanup complete.\n")


if __name__ == "__main__":
    run_cleanup()
