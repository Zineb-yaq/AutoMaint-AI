# AutoMaint AI

**Assistant documentaire multimodal et agentique pour la maintenance automobile, spécialisé Renault**

Ce projet académique suit la feuille de route en quatre étapes du projet intégrateur d'IA générative : RAG textuel, multimodalité, agents et MCP, puis bot et déploiement. Le domaine choisi est l'entretien des véhicules **Renault**, sur deux familles : **Clio IV** et **Mégane III**. Aucun véhicule Dacia ou d'une autre marque n'est pris en charge.

## État actuel : V1, assistant textuel (étape 1)

- **Assistant documentaire (RAG)** : une question technique reçoit une réponse construite à partir de 43 documents. Chaque affirmation est rattachée à son **document et sa page**.
  - Corpus : articles Wikipédia en PDF, licence CC BY-SA 4.0, décrits dans [`data/corpus/manifest.json`](data/corpus/manifest.json).
  - Ingestion avec PyMuPDF, embeddings **BGE-M3**, index **Qdrant**, chaîne **LangChain**, LLM local **Qwen2.5 3B** via **Ollama**.
  - Filtrage par droits côté serveur : documents `public` et documents `atelier`, ces derniers réservés aux détenteurs du jeton.
- **Pré-diagnostic par règles** (prototype initial) : symptômes, codes OBD-II, voyants, pannes connues et rapport PDF.
- **Interface web** HTML/CSS/JS servie par FastAPI, avec deux onglets.

**Important :** l'assistant ne pose aucun diagnostic garanti et ne remplace pas un technicien habilité. Le corpus est encyclopédique et ne contient pas de données constructeur.

Documents de l'étape 1 : [note de cadrage et architecture (L1.1)](docs/NOTE_DE_CADRAGE.md), [rapport de tests (L1.6)](docs/RAPPORT_TESTS_L1.md).

## Installation (Python 3.11 ou 3.12)

```bash
python -m venv .venv
# Windows PowerShell : .venv\Scripts\Activate.ps1
# macOS / Linux : source .venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu   # PyTorch version processeur (plus léger)
pip install -r requirements.txt
copy .env.example .env    # (macOS / Linux : cp .env.example .env), puis choisir un ATELIER_TOKEN
```

### Modèle de langage (Ollama + Qwen2.5)

Avec Docker Desktop, il suffit de lancer :

```bash
docker compose up -d ollama
docker compose exec ollama ollama pull qwen2.5:3b
```

Sans Ollama, l'assistant fonctionne quand même en **mode extractif** : il renvoie les passages pertinents et leurs références, sans texte généré.

## Construire l'index documentaire

```bash
python scripts/collect_corpus.py   # facultatif : les PDF sont déjà fournis dans data/corpus/
python scripts/build_index.py      # PDF -> passages -> embeddings BGE-M3 -> Qdrant (environ 10 min sur processeur)
```

Le premier lancement télécharge BGE-M3 (environ 2,3 Go). Par défaut, Qdrant fonctionne en mode local, dans le dossier `data/qdrant/`. Pour utiliser un serveur Qdrant : `docker compose up -d qdrant`, puis `QDRANT_URL=http://localhost:6333` dans `.env`.

## Exécution

```bash
python -m uvicorn backend.main:app
```

- Interface : http://127.0.0.1:8000
- API interactive : http://127.0.0.1:8000/docs

En mode Qdrant local, un seul processus peut ouvrir l'index : arrêtez le serveur avant de lancer `build_index.py` ou `evaluate_rag.py`.

### Principales routes

| Route | Rôle |
|---|---|
| `POST /ask` | Question documentaire `{question, family?}`, avec l'en-tête facultatif `X-Access-Token` → réponse et citations |
| `GET /documents` | Documents visibles selon les droits |
| `POST /diagnose`, `POST /report` | Pré-diagnostic par règles et rapport PDF |

## Tests et évaluation

```bash
python -m pytest -q                  # tests automatiques (sans modèle : faux embeddings, Qdrant en mémoire)
python scripts/evaluate_rag.py --llm # évaluation sur l'index réel : Hit@5, MRR, fuites d'accès, hors sujet, citations
```

## Architecture

- `backend/` : API FastAPI (`main.py`), moteur de règles, rapport PDF
  - `backend/rag/` : assistant documentaire (configuration, ingestion, embeddings, index Qdrant, droits d'accès, chaîne LangChain)
- `frontend/` : interface web servie par FastAPI
- `scripts/` : collecte du corpus, construction de l'index, évaluation
- `data/corpus/` : PDF du corpus et manifeste (sources, licences, révisions, familles, niveaux d'accès)
- `tests/` : tests automatiques
- `docs/` : note de cadrage, rapport de tests, feuille de route
- `docker-compose.yml` : Qdrant et Ollama (facultatifs)

## Prochaines étapes

Étape 2 (multimodalité), étape 3 (agents et MCP), étape 4 (bot et déploiement) : voir [la feuille de route](docs/ROADMAP.md).

## Licences et confidentialité

Les documents de `data/corpus/` proviennent de Wikipédia (CC BY-SA 4.0) : leur source et leur révision sont indiquées dans le manifeste. Ne publiez pas de clés, de jetons, d'immatriculations, de VIN, de dossiers clients ni de documents propriétaires sans autorisation.
