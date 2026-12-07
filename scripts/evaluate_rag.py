"""Évaluation de l'assistant documentaire sur l'index réel (livrable L1.6).

Mesure :
  1. la qualité de la recherche : le bon document est-il dans les 5 premiers passages ? (Hit@5, MRR@5) ;
  2. le contrôle d'accès : un utilisateur public reçoit-il un passage "atelier" ? (doit être 0) ;
  3. le comportement hors sujet : une question sans rapport doit être refusée (aucun passage au-dessus du seuil) ;
  4. avec --llm : la présence de citations valides dans les réponses générées et la latence.

Utilisation (serveur FastAPI arrêté en mode Qdrant local) :  python scripts/evaluate_rag.py [--llm]
"""
# ↑ Docstring du module
import json  # Écriture des résultats détaillés
import statistics  # Moyennes
import sys  # Arguments de la ligne de commande
import time  # Mesure de la latence
from pathlib import Path  # Chemins

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # Rend "backend" importable

from backend.rag import config  # noqa: E402  # Paramètres (seuil, nombre de passages)
from backend.rag.access import allowed_access  # noqa: E402  # Droits par rôle
from backend.rag.chain import RagPipeline, get_llm  # noqa: E402  # Chaîne RAG
from backend.rag.embeddings import get_embedder  # noqa: E402  # Modèle BGE-M3
from backend.rag.index import get_client, search  # noqa: E402  # Recherche Qdrant

RESULTS_PATH = config.ROOT / "docs" / "evaluation_L1.json"  # Résultats détaillés

# (question, documents attendus (un seul suffit), famille facultative)
QUESTIONS = [  # Questions de référence et documents qui contiennent la réponse
    ("À quoi sert la vanne EGR ?", ["fr_Recirculation_des_gaz_d_échappement"], None),
    ("Pourquoi le filtre à particules se colmate-t-il ?", ["fr_Filtre_à_particules", "en_Diesel_particulate_filter"], None),
    ("Comment fonctionne un turbocompresseur ?", ["fr_Turbocompresseur"], None),
    ("Quel est le rôle des bougies de préchauffage sur un moteur diesel ?", ["fr_Bougie_de_préchauffage"], None),
    ("Que mesure la sonde lambda ?", ["fr_Sonde_lambda"], None),
    ("À quoi sert le pot catalytique ?", ["fr_Pot_catalytique"], None),
    ("Quand faut-il remplacer la courroie de distribution ?", ["fr_Courroie_synchrone"], None),
    ("Quels sont les symptômes d'un joint de culasse défectueux ?", ["fr_Joint_de_culasse"], None),
    ("Comment fonctionne l'injection directe à rampe commune ?", ["fr_Injection_directe_à_rampe_commune", "fr_Injection__moteur"], None),
    ("Qu'est-ce que le diagnostic embarqué OBD ?", ["fr_Diagnostic_embarqué__automobile", "en_OBD_II_PIDs"], None),
    ("Quels moteurs équipent la Clio IV ?", ["fr_Renault_Clio_IV", "en_Renault_Clio"], "clio_iv"),
    ("En quelle année la Mégane III a-t-elle été lancée ?", ["fr_Renault_Mégane_III", "en_Renault_Mégane"], "megane_iii"),
    ("Quelles sont les caractéristiques du moteur diesel K9K 1.5 dCi ?", ["fr_Moteur_K_Renault", "en_Renault_K_Type_engine"], None),
    ("Quelles voitures utilisent le moteur essence 1.2 TCe H5Ft ?", ["fr_Moteur_H_Renault_Nissan"], None),
    ("Pourquoi faut-il faire la vidange de l'huile moteur régulièrement ?", ["fr_Vidange", "fr_Huile_moteur"], None),
    ("Pourquoi faut-il remplacer le liquide de frein ?", ["fr_Liquide_de_frein"], None),
    ("Comment lire le marquage d'un pneu ?", ["fr_Pneumatique__véhicule"], None),
    ("Comment fonctionne une batterie de voiture au plomb ?", ["fr_Batterie_automobile"], None),
    ("Quel est le rôle du liquide de refroidissement ?", ["fr_Liquide_de_refroidissement"], None),
    ("Comment fonctionne un embrayage ?", ["fr_Embrayage"], None),
    ("What does a dual-mass flywheel do?", ["en_Dual_mass_flywheel", "fr_Volant_d_inertie"], None),
    ("Comment fonctionne le démarreur d'une voiture ?", ["fr_Démarreur"], None),
]  # Fin des questions
OFF_TOPIC = ["Quelle est la capitale du Japon ?", "Donne-moi une recette de tarte aux pommes.",  # Questions sans rapport
             "Qui a gagné la coupe du monde de football 2018 ?"]  # Elles doivent être refusées


def main() -> None:  # Point d'entrée
    use_llm = "--llm" in sys.argv  # Évaluer aussi la génération ?
    client, embedder = get_client(), get_embedder()  # Composants réels
    report = {"top_k": config.TOP_K, "min_score": config.MIN_SCORE, "retrieval": [], "access": [], "off_topic": [], "llm": []}  # Résultats

    hits, reciprocal = 0, []  # Compteurs de recherche
    leaks = 0  # Passages atelier reçus par un utilisateur public
    for question, expected, family in QUESTIONS:  # Pour chaque question de référence
        vector = embedder.embed([question])[0]  # Vecteur de la question
        results = search(client, vector, allowed_access("atelier"), family, config.TOP_K)  # Recherche avec tous les droits
        ranks = [i for i, r in enumerate(results, start=1) if r["doc_id"] in expected]  # Rangs des bons documents
        rank = ranks[0] if ranks else None  # Meilleur rang (None si absent)
        hits += rank is not None  # Compte une réussite
        reciprocal.append(1 / rank if rank else 0.0)  # Rang réciproque (1, 1/2, 1/3...)
        report["retrieval"].append({"question": question, "expected": expected, "rank": rank,  # Détail de la question
                                    "top": [(r["doc_id"], r["page"], r["score"]) for r in results]})  # Passages obtenus
        public = search(client, vector, allowed_access("public"), family, config.TOP_K)  # Même question en tant que public
        leaked = [r["doc_id"] for r in public if r["access"] != "public"]  # Passages non autorisés reçus
        leaks += len(leaked)  # Compte les fuites
        report["access"].append({"question": question, "public_docs": [r["doc_id"] for r in public], "leaked": leaked})  # Détail
        print(f"{'OK ' if rank else 'RATE'} rang={rank}  {question}")  # Progression

    refused = 0  # Questions hors sujet correctement refusées
    for question in OFF_TOPIC:  # Pour chaque question hors sujet
        results = search(client, embedder.embed([question])[0], allowed_access("atelier"), None, config.TOP_K)  # Recherche
        best = results[0]["score"] if results else 0.0  # Meilleur score obtenu
        refused += best < config.MIN_SCORE  # Refusée si sous le seuil
        report["off_topic"].append({"question": question, "best_score": best})  # Détail
        print(f"HORS SUJET meilleur score={best:.3f}  {question}")  # Progression

    if use_llm:  # Évaluation de la génération
        pipeline = RagPipeline(client, embedder, get_llm())  # Chaîne complète
        for question, _, family in QUESTIONS:  # Pour chaque question
            start = time.time()  # Début
            result = pipeline.answer(question, role="atelier", family=family)  # Réponse
            report["llm"].append({"question": question, "mode": result["mode"], "seconds": round(time.time() - start, 1),  # Mode et durée
                                  "cited": [c["n"] for c in result["citations"] if c["cited"]], "answer": result["answer"]})  # Citations et texte
            print(f"LLM {result['mode']} {report['llm'][-1]['seconds']} s cites={report['llm'][-1]['cited']}  {question}")  # Progression

    n = len(QUESTIONS)  # Nombre de questions
    summary = {  # Synthèse chiffrée
        "questions": n, "hit_at_5": round(hits / n, 3), "mrr_at_5": round(statistics.mean(reciprocal), 3),  # Recherche
        "access_leaks": leaks, "off_topic_refused": f"{refused}/{len(OFF_TOPIC)}",  # Accès et hors sujet
    }  # Fin de la synthèse
    if report["llm"]:  # Si la génération a été évaluée
        generated = [r for r in report["llm"] if r["mode"] == "llm"]  # Réponses réellement générées
        summary["llm_answers"] = len(generated)  # Nombre de réponses générées
        summary["llm_with_valid_citation"] = sum(bool(r["cited"]) for r in generated)  # Réponses citant au moins un passage existant
        summary["llm_median_seconds"] = statistics.median(r["seconds"] for r in generated) if generated else None  # Latence médiane
    report["summary"] = summary  # Ajoute la synthèse
    RESULTS_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")  # Sauvegarde
    print("\nSYNTHÈSE :", json.dumps(summary, ensure_ascii=False))  # Affiche la synthèse
    print(f"Détails : {RESULTS_PATH}")  # Emplacement des détails


if __name__ == "__main__":  # Exécuté seulement quand on lance le fichier directement
    main()  # Lance l'évaluation
