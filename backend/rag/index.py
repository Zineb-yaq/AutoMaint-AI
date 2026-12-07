"""Index vectoriel Qdrant (livrable L1.3) : stockage des passages et recherche filtrée par droits d'accès."""  # Docstring du module
import uuid  # Génération d'identifiants stables pour les points Qdrant
from functools import lru_cache  # Une seule connexion Qdrant partagée

from qdrant_client import QdrantClient, models  # Client Qdrant et types (filtres, paramètres)

from backend.rag.config import COLLECTION, QDRANT_PATH, QDRANT_URL  # Paramètres de connexion

ID_NAMESPACE = uuid.UUID("6f1c2b1e-3a52-4c1e-9a77-0b7f3f2d9a10")  # Espace de noms fixe : un même passage garde toujours le même identifiant


@lru_cache(maxsize=1)  # Une seule connexion pour toute l'application
def get_client() -> QdrantClient:  # Renvoie le client Qdrant
    if QDRANT_URL:  # Si un serveur est configuré (ex. Qdrant lancé par Docker Compose)...
        return QdrantClient(url=QDRANT_URL)  # ... connexion réseau
    QDRANT_PATH.mkdir(parents=True, exist_ok=True)  # Sinon, mode local embarqué : crée le dossier de stockage
    return QdrantClient(path=str(QDRANT_PATH))  # Base stockée dans data/qdrant (un seul processus à la fois)


def point_id(chunk_id: str) -> str:  # Convertit l'identifiant texte d'un passage en UUID (format exigé par Qdrant)
    return str(uuid.uuid5(ID_NAMESPACE, chunk_id))  # UUID déterministe


def build_index(client: QdrantClient, chunks: list[dict], vectors: list[list[float]],  # Crée (ou recrée) la collection...
                collection: str = COLLECTION) -> int:  # ... et y insère tous les passages ; renvoie le nombre de points
    if client.collection_exists(collection):  # Si la collection existe déjà...
        client.delete_collection(collection)  # ... on la supprime pour repartir d'un index propre
    client.create_collection(collection, vectors_config=models.VectorParams(  # Crée la collection :
        size=len(vectors[0]), distance=models.Distance.COSINE))  # taille des vecteurs et similarité cosinus
    if QDRANT_URL:  # Les index de champs ne servent qu'en mode serveur
        for field in ("access", "family", "doc_id"):  # Champs utilisés dans les filtres
            client.create_payload_index(collection, field, models.PayloadSchemaType.KEYWORD)  # Accélère le filtrage
    points = [models.PointStruct(id=point_id(c["chunk_id"]), vector=v, payload=c)  # Un point = vecteur + passage et métadonnées
              for c, v in zip(chunks, vectors)]  # Associe chaque passage à son vecteur
    for start in range(0, len(points), 256):  # Envoi par lots de 256 points
        client.upsert(collection, points=points[start:start + 256])  # Insère le lot
    return len(points)  # Nombre de passages indexés


def search(client: QdrantClient, vector: list[float], allowed_access: list[str], family: str | None = None,  # Recherche les passages proches...
           limit: int = 5, collection: str = COLLECTION) -> list[dict]:  # ... autorisés pour l'utilisateur
    conditions = [models.FieldCondition(key="access", match=models.MatchAny(any=allowed_access))]  # Filtre obligatoire : niveaux d'accès autorisés
    if family:  # Si une famille de véhicule est précisée...
        conditions.append(models.FieldCondition(key="family", match=models.MatchAny(any=[family, "commun"])))  # ... ses documents + les documents communs
    hits = client.query_points(collection, query=vector, limit=limit,  # Recherche des plus proches voisins...
                               query_filter=models.Filter(must=conditions), with_payload=True).points  # ... avec le filtre appliqué DANS Qdrant
    return [{**hit.payload, "score": round(hit.score, 4)} for hit in hits]  # Passages avec leur score de similarité


def list_documents(client: QdrantClient, allowed_access: list[str], collection: str = COLLECTION) -> list[dict]:  # Documents visibles par l'utilisateur
    if not client.collection_exists(collection):  # Index pas encore construit
        return []  # Aucun document
    documents, offset = {}, None  # Documents trouvés (par identifiant) et position de lecture
    flt = models.Filter(must=[models.FieldCondition(key="access", match=models.MatchAny(any=allowed_access))])  # Même filtre de droits
    while True:  # Parcourt toute la collection par pages
        points, offset = client.scroll(collection, scroll_filter=flt, limit=512, offset=offset, with_payload=True)  # Page suivante
        for p in points:  # Pour chaque passage
            documents.setdefault(p.payload["doc_id"], {k: p.payload.get(k) for k in  # Garde une entrée par document
                                 ("doc_id", "title", "family", "access", "url", "license", "language")})  # Métadonnées utiles
        if offset is None:  # Plus de page
            break  # Fin du parcours
    return sorted(documents.values(), key=lambda d: (d["family"], d["title"]))  # Liste triée par famille puis titre
