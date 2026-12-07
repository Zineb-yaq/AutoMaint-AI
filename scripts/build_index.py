"""Construit l'index : extraction des PDF -> passages -> embeddings BGE-M3 -> Qdrant (livrables L1.2 et L1.3).

Utilisation (depuis la racine du projet, serveur FastAPI arrêté en mode local) :  python scripts/build_index.py
"""
# ↑ Docstring du module
import sys  # Accès à sys.path
import time  # Mesure de la durée
from pathlib import Path  # Manipulation des chemins

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # Rend le package "backend" importable depuis scripts/

from backend.rag.config import CHUNKS_PATH, COLLECTION, EMBEDDING_MODEL, QDRANT_PATH, QDRANT_URL  # noqa: E402  # Paramètres
from backend.rag.embeddings import get_embedder  # noqa: E402  # Modèle d'embeddings
from backend.rag.index import build_index, get_client  # noqa: E402  # Fonctions Qdrant
from backend.rag.ingest import extract_chunks, load_manifest, save_chunks  # noqa: E402  # Fonctions d'ingestion


def main() -> None:  # Point d'entrée
    start = time.time()  # Heure de début
    manifest = load_manifest()  # Liste des documents
    chunks, stats = extract_chunks(manifest)  # Extraction et découpage
    save_chunks(chunks)  # Sauvegarde des passages pour inspection
    print(f"Ingestion : {stats}  ->  {CHUNKS_PATH}")  # Statistiques d'ingestion
    print(f"Calcul des embeddings avec {EMBEDDING_MODEL} (processeur, plusieurs minutes)…")  # Information
    vectors = get_embedder().embed([c["text"] for c in chunks])  # Vecteurs de tous les passages
    count = build_index(get_client(), chunks, vectors)  # Insertion dans Qdrant
    where = QDRANT_URL or QDRANT_PATH  # Emplacement de l'index
    print(f"Index « {COLLECTION} » : {count} passages ({where}) en {time.time() - start:.0f} s")  # Bilan


if __name__ == "__main__":  # Exécuté seulement quand on lance le fichier directement
    main()  # Lance la construction
