# Feuille de route AutoMaint AI

Adaptation de la feuille de route du projet intégrateur (4 étapes, incréments d'une seule application) au domaine automobile Renault.

- [x] Prototype initial : interface, API et moteur de règles illustratif
- [x] **Étape 1 : socle documentaire et RAG textuel (V1).** Corpus de 43 documents, PyMuPDF, BGE-M3, Qdrant, LangChain, FastAPI, citations document et page, filtrage par droits.
  - [ ] À faire : confirmer avec l'encadrant l'interface (Streamlit ou HTML) et l'usage des notices Renault.
- [ ] **Étape 2 : multimodalité et fine-tuning (V2).** VLM Qwen2.5-VL, recherche texte-image, fusion et reranking, reranker adapté (nDCG@5, MRR@10), sorties Pydantic.
- [ ] **Étape 3 : orchestration agentique et MCP (V3).** Graphe LangGraph, serveur MCP (historique véhicule, tickets), approbation humaine, idempotence.
- [ ] **Étape 4 : bot, sécurité et déploiement (V4).** Bot Telegram ou Discord, identités, Docker Compose, tests de sécurité, environ 150 scénarios d'évaluation.

## Qualité et sécurité

Les suggestions automatiques sont des hypothèses, jamais un diagnostic certifié.
N'intégrez pas de manuels constructeurs sous licence sans autorisation.
N'enregistrez pas de VIN ni de données clients dans le dépôt public.
