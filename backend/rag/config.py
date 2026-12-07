"""Paramètres de l'assistant documentaire, lus dans les variables d'environnement ou le fichier .env."""  # Docstring du module
import os  # Accès aux variables d'environnement
from pathlib import Path  # Manipulation des chemins

ROOT = Path(__file__).resolve().parents[2]  # Racine du projet (backend/rag/config.py -> remonte de 2 dossiers)
DATA_DIR = ROOT / "data"  # Dossier des données
CORPUS_DIR = DATA_DIR / "corpus"  # PDF du corpus et manifeste
MANIFEST_PATH = CORPUS_DIR / "manifest.json"  # Description des documents (source, licence, famille, accès)
CHUNKS_PATH = DATA_DIR / "chunks.jsonl"  # Passages extraits (une ligne JSON par passage)


def _load_dotenv(path: Path) -> None:  # Lecteur minimal de fichier .env (évite une dépendance supplémentaire)
    if not path.exists():  # Pas de fichier .env...
        return  # ... rien à faire
    for line in path.read_text(encoding="utf-8").splitlines():  # Pour chaque ligne du fichier
        line = line.strip()  # Retire les espaces
        if not line or line.startswith("#") or "=" not in line:  # Ignore lignes vides, commentaires et lignes invalides
            continue  # Passe à la ligne suivante
        key, value = line.split("=", 1)  # Sépare NOM=valeur
        os.environ.setdefault(key.strip(), value.strip())  # N'écrase pas une variable déjà définie dans le système


_load_dotenv(ROOT / ".env")  # Charge le .env au premier import

QDRANT_URL = os.getenv("QDRANT_URL") or None  # URL d'un serveur Qdrant (Docker) ; vide = mode local embarqué
QDRANT_PATH = DATA_DIR / "qdrant"  # Dossier de stockage du mode local embarqué
COLLECTION = os.getenv("QDRANT_COLLECTION", "automaint_docs")  # Nom de la collection Qdrant
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3")  # Modèle d'embeddings (multilingue, 1024 dimensions)
TOP_K = int(os.getenv("RAG_TOP_K", "5"))  # Nombre de passages récupérés par question
MIN_SCORE = float(os.getenv("RAG_MIN_SCORE", "0.55"))  # Similarité minimale (calibrée : bonnes réponses >= 0,65, hors sujet <= 0,44)
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama")  # "ollama" (modèle local à poids ouverts) ou "none" (mode extractif)
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")  # Adresse du serveur Ollama
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")  # Modèle utilisé (petit modèle Qwen, adapté à un PC sans carte graphique)
ATELIER_TOKEN = os.getenv("ATELIER_TOKEN") or None  # Jeton donnant accès aux documents "atelier" ; non défini = accès atelier désactivé
