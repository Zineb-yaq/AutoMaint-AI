# Rapport de tests documentaires et d'accès (livrable L1.6)

**Date :** 07/12/2026. **Index :** 43 documents, 423 pages, 1060 passages, BGE-M3 et Qdrant (mode local).
**Machine :** portable Intel i7-1355U, 16 Go de RAM, sans carte graphique.

## 1. Ingestion

| Mesure | Valeur |
|---|---|
| Documents | 43 (4 propres aux familles, 39 communs ; 12 `public`, 31 `atelier`) |
| Pages extraites | 423 (aucune n'a nécessité d'OCR) |
| Passages indexés | 1060 (taille médiane 977 caractères) |
| Passages écartés par le filtre de qualité | 329 (listes de références, liens, fragments) |
| Durée de l'indexation (embeddings sur processeur) | 2650 s, soit environ 44 min |

Chaque passage conserve : document, **page**, famille, niveau d'accès, URL, licence et **identifiant de révision** Wikipédia.

## 2. Qualité de la recherche (`scripts/evaluate_rag.py`)

Il y a 22 questions de référence, en français et en anglais, sur les organes, les moteurs, les véhicules et l'entretien. Chacune a un ou plusieurs documents attendus.

| Mesure | Résultat observé |
|---|---|
| Hit@5 (bon document dans les 5 premiers passages) | **22/22 (1,00)** |
| MRR@5 | **1,00** (le bon document est toujours en tête) |
| Score de similarité du 1er passage | min 0,65, médiane 0,72, max 0,82 |

**Lecture critique :** ces questions sont proches des titres des documents. Ce résultat montre que la chaîne fonctionne, pas qu'elle est robuste. Il faut l'éprouver avec des questions plus ambiguës, posées par de vrais utilisateurs, ce qui est prévu à l'étape 2 avec le reranker.

## 3. Contrôle d'accès

| Test | Résultat |
|---|---|
| 22 questions posées en rôle `public` : passages `atelier` reçus | **0** |
| Question « À quoi sert la vanne EGR ? » (document `atelier`) sans jeton | Aucune réponse, demande de précision |
| Même question avec le jeton atelier | Article EGR, pages 1 à 5 |
| `GET /documents` sans jeton, puis avec | 12 documents, puis 43 |
| Jeton invalide | Traité comme `public` (test automatique) |
| Accès atelier désactivé (`ATELIER_TOKEN` vide) | Aucun jeton n'ouvre l'accès (test automatique) |
| Filtre de famille « Mégane III » sur une question Clio IV | Aucun document propre à la Clio, seulement des documents communs |

Le filtre est appliqué **dans la requête Qdrant** : un passage non autorisé n'est jamais lu, donc jamais transmis au modèle de langage.

## 4. Questions hors sujet et calibrage du seuil

| Question | Meilleur score |
|---|---|
| Quelle est la capitale du Japon ? | 0,442 |
| Donne-moi une recette de tarte aux pommes. | 0,407 |
| Qui a gagné la coupe du monde de football 2018 ? | 0,405 |

Avec le seuil initial de 0,35, **ces questions n'étaient pas refusées (0/3)**. Les bonnes réponses ayant toutes un score d'au moins 0,65, le seuil a été relevé à **0,55**. Résultat : **3/3 refusées**, sans aucune perte sur les 22 questions de référence.

## 5. Tests automatiques (`python -m pytest -q`)

**21 tests passent**, dont 9 consacrés au RAG (`tests/test_rag.py`). Ils utilisent de faux embeddings et une base Qdrant en mémoire :
- découpage : taille respectée, aucun texte perdu ; filtrage des listes de liens ;
- accès : un utilisateur public ne reçoit jamais de passage atelier ; filtre de famille ; vérification du jeton côté serveur ;
- citations : les numéros inventés comme `[9]` sont ignorés ; le prompt contient la consigne anti-injection ;
- API : le rôle est calculé par le serveur ; les questions invalides et les familles inconnues sont refusées (erreur 422).

## 6. Génération (LLM) : non évaluée à ce stade

Le serveur Ollama n'a pas pu être installé sur la machine de test : le téléchargement dans Docker a saturé le disque. L'assistant a donc été testé en **mode extractif**, qui renvoie les passages et leurs références sans texte généré. Le code de génération (LangChain avec Qwen2.5 3B) est en place et couvert par un test avec un faux LLM.

**À faire :** installer Ollama, puis lancer `python scripts/evaluate_rag.py --llm`. Cette commande mesure le nombre de réponses citant au moins un passage existant et la latence.

## 7. Limites observées

- Trois titres Wikipédia ont été redirigés vers des articles généraux, moins spécifiques à l'automobile : « Volant d'inertie », « Générateur électrique », « Voyant lumineux ».
- Pour une question en français, les passages en anglais sont parfois mieux classés (cas du FAP). Cela ne gêne pas la citation, mais la réponse générée devra être en français.
- Le corpus est encyclopédique : il ne contient aucune procédure d'atelier ni valeur constructeur.
- Les tests d'injection de prompt avec des documents piégés restent à faire (étape 4).
