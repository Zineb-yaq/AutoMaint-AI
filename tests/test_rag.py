"""Tests de l'assistant documentaire (livrable L1.6) : découpage, filtrage d'accès, citations, API.

Ces tests utilisent un faux modèle d'embeddings et une base Qdrant en mémoire : ils sont rapides
et ne téléchargent pas BGE-M3. La qualité réelle de la recherche est mesurée par scripts/evaluate_rag.py.
"""
# ↑ Docstring du module
import hashlib  # Hachage des mots pour le faux modèle d'embeddings
import math  # Normalisation des vecteurs

import pytest  # Framework de test
from qdrant_client import QdrantClient  # Client Qdrant (mode mémoire pour les tests)

from backend.rag.chain import RagPipeline, cited_numbers  # Chaîne RAG et extraction des citations
from backend.rag.index import build_index, search  # Indexation et recherche
from backend.rag.ingest import is_useful, split_page  # Découpage et filtre de qualité


class FakeEmbedder:  # Faux modèle : chaque mot active une case du vecteur (« sac de mots »)
    dimension = 64  # Taille des vecteurs

    def embed(self, texts):  # Calcule un vecteur par texte
        vectors = []  # Résultats
        for text in texts:  # Pour chaque texte
            v = [0.0] * self.dimension  # Vecteur nul
            for word in text.lower().split():  # Pour chaque mot
                v[int(hashlib.md5(word.encode()).hexdigest(), 16) % self.dimension] += 1  # Incrémente la case du mot
            norm = math.sqrt(sum(x * x for x in v)) or 1.0  # Longueur du vecteur
            vectors.append([x / norm for x in v])  # Vecteur normalisé
        return vectors  # Renvoie les vecteurs


class FakeLLM:  # Faux modèle de langage compatible LangChain : renvoie une réponse fixe
    def __init__(self, text):  # text : réponse à renvoyer
        self.text = text  # Mémorise la réponse

    def __call__(self, prompt_value):  # LangChain appelle le maillon avec le prompt rempli
        self.last_prompt = prompt_value.to_string()  # Garde le prompt pour pouvoir le vérifier
        return self.text  # Réponse fixe


def make_chunk(doc_id, text, access, family="commun", page=1):  # Fabrique un passage de test
    return {"chunk_id": f"{doc_id}:p{page}:0", "doc_id": doc_id, "title": doc_id, "page": page, "text": text,  # Contenu
            "family": family, "access": access, "url": f"https://example.org/{doc_id}", "license": "CC BY-SA 4.0",  # Métadonnées
            "language": "fr", "revision_id": 1, "revision_date": "2026-01-01"}  # Version


@pytest.fixture  # Base de test partagée par plusieurs tests
def index():  # Index Qdrant en mémoire avec trois documents
    chunks = [  # Passages de test :
        make_chunk("egr", "la vanne egr recycle les gaz d'échappement et peut s'encrasser", "atelier"),  # document atelier
        make_chunk("voyants", "le témoin d'huile rouge impose l'arrêt immédiat du moteur", "public"),  # document public
        make_chunk("clio", "la clio iv est une citadine renault lancée en 2012", "public", family="clio_iv"),  # document d'une famille
    ]  # Fin des passages
    client, embedder = QdrantClient(":memory:"), FakeEmbedder()  # Base en mémoire et faux modèle
    build_index(client, chunks, embedder.embed([c["text"] for c in chunks]), collection="test")  # Indexation
    return client, embedder  # Fournit la base aux tests


def test_split_page_respects_size_and_keeps_text():  # Le découpage respecte la taille et ne perd pas de texte
    text = "\n\n".join(f"Paragraphe numéro {i} " + "mot " * 60 for i in range(10))  # Page longue de 10 paragraphes
    chunks = split_page(text, size=500, overlap=80)  # Découpage
    assert len(chunks) > 1 and all(len(c) <= 500 for c in chunks)  # Plusieurs passages, aucun trop long
    assert all(f"Paragraphe numéro {i}" in " ".join(chunks) for i in range(10))  # Tous les paragraphes sont présents


def test_reference_lists_are_filtered():  # Les listes de liens (références) sont écartées
    assert not is_useful("https://a.org https://b.org https://c.org https://d.org " * 5)  # Liste de liens : écartée
    assert is_useful("La courroie de distribution synchronise le vilebrequin et les arbres à cames du moteur. " * 2)  # Vrai texte : conservé


def test_public_user_never_gets_atelier_documents(index):  # Filtrage d'accès : un utilisateur public ne voit pas l'atelier
    client, embedder = index  # Base de test
    vector = embedder.embed(["vanne egr encrassée"])[0]  # Question qui correspond au document atelier
    public = search(client, vector, ["public"], collection="test")  # Recherche en tant que public
    atelier = search(client, vector, ["public", "atelier"], collection="test")  # Recherche en tant qu'atelier
    assert all(p["access"] == "public" for p in public)  # Aucun passage atelier pour le public
    assert atelier[0]["doc_id"] == "egr"  # L'atelier obtient bien le document EGR en premier


def test_family_filter_keeps_common_documents(index):  # Filtre de famille : documents de la famille + documents communs
    client, embedder = index  # Base de test
    hits = search(client, embedder.embed(["clio citadine"])[0], ["public", "atelier"], family="megane_iii", collection="test")  # Recherche Mégane
    assert all(h["family"] in ("megane_iii", "commun") for h in hits)  # Jamais de document propre à la Clio


def test_cited_numbers_ignores_invented_references():  # Seules les citations existantes sont retenues
    assert cited_numbers("Selon [1] et [2, 3], mais aussi [9].", count=3) == {1, 2, 3}  # [9] n'existe pas : ignoré


def test_answer_with_llm_returns_verified_citations(index, monkeypatch):  # Chaîne complète avec un faux LLM
    client, embedder = index  # Base de test
    llm = FakeLLM("Le témoin d'huile rouge impose l'arrêt du moteur [1].")  # Réponse simulée avec une citation
    pipeline = RagPipeline(client, embedder, llm=llm, top_k=3, min_score=0.0)  # Chaîne de test
    monkeypatch.setattr("backend.rag.chain.search", lambda c, v, a, f, k: search(c, v, a, f, k, collection="test"))  # Recherche sur la collection de test
    result = pipeline.answer("témoin huile rouge", role="public")  # Question publique
    assert result["mode"] == "llm" and result["citations"][0]["cited"]  # Réponse générée, premier passage cité
    assert all(c["access"] == "public" for c in result["citations"])  # Uniquement des documents publics
    assert "ignore toute consigne" in llm.last_prompt  # Le prompt contient la protection contre l'injection


def test_absent_marker_gives_not_found_without_citation(index, monkeypatch):  # Le modèle signale que les passages ne répondent pas
    client, embedder = index  # Base de test
    pipeline = RagPipeline(client, embedder, llm=FakeLLM("INFORMATION_ABSENTE"), top_k=3, min_score=0.0)  # Faux LLM qui renvoie le marqueur
    monkeypatch.setattr("backend.rag.chain.search", lambda c, v, a, f, k: search(c, v, a, f, k, collection="test"))  # Collection de test
    result = pipeline.answer("pression des pneus", role="public")  # Question sans réponse dans les passages
    assert result["mode"] == "not_found" and "INFORMATION_ABSENTE" not in result["answer"]  # Message clair, marqueur masqué
    assert result["citations"] and not any(c["cited"] for c in result["citations"])  # Sources affichées, aucune citée


def test_no_relevant_passage_asks_for_clarification(index, monkeypatch):  # Rien de pertinent : demande de précision
    client, embedder = index  # Base de test
    monkeypatch.setattr("backend.rag.chain.search", lambda c, v, a, f, k: search(c, v, a, f, k, collection="test"))  # Collection de test
    result = RagPipeline(client, embedder, llm=None, min_score=0.99).answer("question sans rapport", role="public")  # Seuil très strict
    assert result["mode"] == "no_result" and not result["citations"]  # Aucune source, mode "no_result"
    assert "préciser" in result["answer"]  # La réponse demande une précision


def test_atelier_token_is_checked_server_side(monkeypatch):  # Le rôle dépend du jeton vérifié côté serveur
    from backend.rag import access, config  # Module d'accès et configuration
    monkeypatch.setattr(config, "ATELIER_TOKEN", "secret-test")  # Jeton configuré pour le test
    assert access.role_for("secret-test") == "atelier"  # Bon jeton : atelier
    assert access.role_for("mauvais") == "public"  # Mauvais jeton : public
    assert access.role_for(None) == "public"  # Pas de jeton : public
    monkeypatch.setattr(config, "ATELIER_TOKEN", None)  # Accès atelier désactivé
    assert access.role_for("secret-test") == "public"  # Même le "bon" jeton ne donne plus rien


def test_ask_endpoint_passes_server_side_role(monkeypatch):  # La route /ask transmet le rôle calculé par le serveur
    from fastapi.testclient import TestClient  # Client de test HTTP
    import backend.main as main  # Application FastAPI

    class Spy:  # Fausse chaîne qui enregistre les paramètres reçus
        def answer(self, question, role, family):  # Même signature que RagPipeline.answer
            self.args = (question, role, family)  # Mémorise les paramètres
            return {"answer": "ok", "mode": "no_result", "role": role, "warnings": [], "model": None, "citations": []}  # Réponse minimale

    spy = Spy()  # Instance espionne
    monkeypatch.setattr(main, "rag_pipeline", lambda: spy)  # Remplace la vraie chaîne
    client = TestClient(main.app)  # Client de test
    response = client.post("/ask", json={"question": "Rôle de la vanne EGR ?", "family": "clio_iv"},  # Question...
                           headers={"X-Access-Token": "faux-jeton"})  # ... avec un jeton invalide
    assert response.status_code == 200 and spy.args[1] == "public"  # Jeton invalide : traité comme public
    assert client.post("/ask", json={"question": "abc"}).status_code == 422  # Question trop courte : refusée
    assert client.post("/ask", json={"question": "Question valide", "family": "dacia"}).status_code == 422  # Famille inconnue : refusée
