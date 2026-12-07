"""Calcul des embeddings (représentation vectorielle des textes) avec BGE-M3."""  # Docstring du module
from functools import lru_cache  # Mise en cache : le modèle n'est chargé qu'une seule fois

from backend.rag.config import EMBEDDING_MODEL  # Nom du modèle à utiliser


class Embedder:  # Transforme des textes en vecteurs de nombres ; deux textes de sens proche ont des vecteurs proches
    def __init__(self, model_name: str = EMBEDDING_MODEL):  # model_name : modèle Hugging Face
        from sentence_transformers import SentenceTransformer  # Import ici : bibliothèque lourde, chargée seulement si nécessaire
        self.model = SentenceTransformer(model_name, device="cpu")  # Charge le modèle sur le processeur (pas de carte graphique)
        self.model.max_seq_length = 512  # Limite la longueur traitée (nos passages font environ 300 tokens), pour aller plus vite
        self.dimension = self.model.get_embedding_dimension()  # Taille des vecteurs (1024 pour BGE-M3)

    def embed(self, texts: list[str], batch_size: int = 16) -> list[list[float]]:  # Calcule les vecteurs d'une liste de textes
        vectors = self.model.encode(texts, batch_size=batch_size, normalize_embeddings=True,  # Vecteurs normalisés (longueur 1)...
                                    show_progress_bar=len(texts) > 50)  # ... avec barre de progression pour les gros lots
        return vectors.tolist()  # Convertit en listes Python


@lru_cache(maxsize=1)  # Une seule instance partagée par toute l'application
def get_embedder() -> Embedder:  # Renvoie l'Embedder (créé au premier appel)
    return Embedder()  # Chargement du modèle (quelques secondes ; téléchargement d'environ 2,3 Go la première fois)
