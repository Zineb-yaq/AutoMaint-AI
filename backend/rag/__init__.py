# Package "rag" : assistant documentaire (étape 1 de la feuille de route).
# config.py     -> paramètres (variables d'environnement / fichier .env)
# ingest.py     -> extraction des PDF (PyMuPDF) et découpage en passages avec métadonnées
# embeddings.py -> calcul des vecteurs (embeddings) avec BGE-M3
# index.py      -> stockage et recherche des passages dans Qdrant, avec filtrage par droits d'accès
# access.py     -> détermination des droits de l'utilisateur
# chain.py      -> chaîne RAG LangChain : recherche, prompt, LLM, citations
