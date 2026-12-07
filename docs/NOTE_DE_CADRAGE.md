# Note de cadrage et d'architecture (livrable L1.1)

**Projet :** AutoMaint AI, assistant documentaire de maintenance automobile spécialisé Renault
**Étape :** 1, socle documentaire et RAG textuel (version V1, assistant textuel)

## 1. Objectif

Répondre à des questions techniques sur l'entretien et les pannes de deux familles de véhicules Renault, **à partir d'un corpus documentaire**, avec des **références vérifiables (document et page)**. L'assistant ne pilote aucun équipement, ne pose aucun diagnostic garanti et ne remplace pas un technicien habilité.

## 2. Périmètre

| Élément | Choix |
|---|---|
| Familles d'équipements | **Clio IV** (2012–2019) et **Mégane III** (2008–2016). Elles partagent les moteurs 1.2 TCe (famille H) et 1.5 dCi (K9K). |
| Utilisateurs | Rôle **public** (conducteur, client) et rôle **atelier** (technicien authentifié par un jeton). |
| Langue | Français, avec quelques documents en anglais : le modèle d'embeddings est multilingue. |
| Hors périmètre de l'étape 1 | Images (étape 2), outils MCP et tickets (étape 3), bot de messagerie (étape 4). |

## 3. Corpus

- **Source :** articles Wikipédia exportés en PDF par l'API officielle (`/api/rest_v1/page/pdf/`).
- **Droits :** licence **CC BY-SA 4.0**. La réutilisation est autorisée à condition de citer la source et de conserver la licence. Chaque document est décrit dans [`data/corpus/manifest.json`](../data/corpus/manifest.json) : URL, licence, **identifiant de révision** (version exacte), date de collecte, famille et niveau d'accès.
- **Collecte reproductible :** `python scripts/collect_corpus.py`.
- **Niveaux d'accès (démonstration du filtrage) :** fiches véhicules, voyants, fluides, pneus et batterie sont en `public`. Fiches techniques moteur et organes sont en `atelier`.
- **Sources écartées :**
  - manuels d'atelier Renault (Dialogys), revues techniques payantes et PDF issus de forums : non autorisés ;
  - notices d'utilisation Renault : en attente de l'accord de l'encadrant ;
  - RappelConso : la base ne contient pas de rappel de voiture Renault (vérifié le 07/12/2026).

## 4. Architecture

```
Navigateur (HTML/CSS/JS)
      │  POST /ask  {question, family}   + en-tête X-Access-Token (facultatif)
      ▼
FastAPI (backend/main.py) ── rôle calculé côté serveur (backend/rag/access.py)
      │
      ▼
Chaîne RAG LangChain (backend/rag/chain.py)
  1. Embedding de la question ......... BGE-M3 (sentence-transformers, CPU)
  2. Recherche filtrée ................ Qdrant : filtre access ∈ droits du rôle, family ∈ {famille, commun}
  3. Seuil de pertinence .............. score cosinus ≥ RAG_MIN_SCORE (0,55), sinon demande de clarification
  4. Prompt + génération .............. Ollama (Qwen2.5 3B, poids ouverts), température 0
  5. Vérification des citations ....... seuls les numéros [n] existants sont retenus
      │
      ▼
Réponse JSON : texte, citations (document, page, URL, licence, révision, score, extrait), mode, avertissements
```

Chaîne d'ingestion (hors ligne) : `scripts/build_index.py`

```
PDF ── PyMuPDF (texte natif ; OCR Tesseract si page scannée et Tesseract installé)
    ── nettoyage + découpage par page (≈1200 caractères, chevauchement 200)
    ── filtre de qualité (listes de liens, références)
    ── métadonnées : doc_id, titre, page, famille, accès, URL, licence, révision
    ── embeddings BGE-M3 (1024 dimensions, normalisés)
    ── Qdrant (collection automaint_docs, distance cosinus)
```

**Un passage ne chevauche jamais deux pages**, ce qui garantit que la citation « page N » est exacte.

## 5. Choix techniques

| Besoin | Choix | Justification |
|---|---|---|
| Extraction PDF | PyMuPDF | Imposé par la feuille de route ; rapide ; numéros de page fiables. |
| Embeddings | BAAI/bge-m3 | Imposé ; multilingue (documents en français et en anglais). |
| Base vectorielle | Qdrant (mode local embarqué, ou serveur Docker) | Imposé ; filtrage par métadonnées exécuté **dans** la base. |
| Orchestration | LangChain (`langchain-core`, `langchain-ollama`) | Imposé ; prompt, LLM et analyse de la sortie forment une chaîne. |
| LLM | Qwen2.5 3B via Ollama | Poids ouverts ; exécutable sur processeur (pas de carte graphique disponible). |
| API | FastAPI | Imposé ; validation Pydantic. |
| Interface | HTML/CSS/JS servi par FastAPI | La feuille de route mentionne Streamlit (L1.5), mais l'encadrant a demandé de ne pas l'utiliser. **À confirmer avec lui.** |

## 6. Sécurité et contraintes transversales

- **Filtrage par droits côté serveur.** Le rôle est déduit d'un jeton comparé en temps constant (`hmac.compare_digest`). Le filtre est appliqué dans la requête Qdrant : un passage non autorisé n'est jamais lu, donc jamais transmis au LLM.
- **Pas de secret dans le code.** Le jeton atelier se trouve dans `.env`, qui n'est pas versionné.
- **Documents considérés comme non fiables.** Le prompt indique au modèle d'ignorer toute consigne contenue dans les passages (protection contre l'injection de prompt).
- **Pas d'invention.** Sous le seuil de pertinence, l'assistant demande une précision. Les citations inventées sont ignorées, et une réponse sans citation est signalée.
- **Pas de diagnostic garanti.** Le prompt impose de renvoyer vers un professionnel dès que la sécurité est en jeu.
- **Mode dégradé.** Si le LLM est indisponible, l'API renvoie les passages pertinents (mode extractif) au lieu d'échouer.

## 7. Correspondance avec les livrables de l'étape 1

| Livrable | Où le trouver |
|---|---|
| L1.1 Note de cadrage et architecture | ce document |
| L1.2 Pipeline d'ingestion | `scripts/collect_corpus.py`, `backend/rag/ingest.py`, `scripts/build_index.py` |
| L1.3 Index Qdrant et métadonnées | `backend/rag/index.py`, `data/corpus/manifest.json` |
| L1.4 API FastAPI et chaîne RAG | `backend/main.py` (`/ask`, `/documents`), `backend/rag/chain.py` |
| L1.5 Interface de démonstration | `frontend/` (onglet « Question documentaire ») |
| L1.6 Rapport de tests documentaires et d'accès | `docs/RAPPORT_TESTS_L1.md`, `tests/test_rag.py`, `scripts/evaluate_rag.py` |

## 8. Limites connues

- Le corpus est **encyclopédique** (Wikipédia), pas constructeur : il ne contient ni couples de serrage, ni procédures d'atelier, ni références de pièces.
- Le petit LLM sur processeur est lent (plusieurs secondes par réponse) et moins précis qu'un grand modèle.
- Le jeton atelier unique est une simplification. La gestion des identités est prévue à l'étape 4.
