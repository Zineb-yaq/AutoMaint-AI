"""Collecte du corpus documentaire (livrable L1.2, première partie).

Télécharge des articles Wikipédia au format PDF (licence CC BY-SA 4.0, réutilisation autorisée
avec citation de la source) et écrit un manifeste décrivant chaque document : source, licence,
révision, famille de véhicule et niveau d'accès.

Utilisation (depuis la racine du projet) :  python scripts/collect_corpus.py
"""
# ↑ Docstring du module : rôle du script et mode d'emploi
import json  # Lecture / écriture du manifeste au format JSON
import sys  # Accès aux arguments et au code de sortie
import time  # Pauses entre les requêtes (respect des limites de Wikipédia)
import urllib.parse  # Encodage des titres d'articles dans les URL
import urllib.request  # Requêtes HTTP sans dépendance supplémentaire
from datetime import date  # Date de collecte enregistrée dans le manifeste
from pathlib import Path  # Manipulation des chemins de fichiers

ROOT = Path(__file__).resolve().parent.parent  # Racine du projet (dossier parent de scripts/)
CORPUS_DIR = ROOT / "data" / "corpus"  # Dossier où sont enregistrés les PDF
MANIFEST = CORPUS_DIR / "manifest.json"  # Fichier décrivant tous les documents
USER_AGENT = "AutoMaint-AI-academic-project/0.2 (educational RAG prototype)"  # Wikipédia demande un User-Agent explicite
PAUSE_S = 2.0  # Pause en secondes entre deux téléchargements

# Familles d'équipements (exigence : 2 familles) : "clio_iv", "megane_iii", et "commun" pour ce qui concerne les deux.
# Niveaux d'accès (démonstration du filtrage par droits) :
#   "public"  : informations destinées à tout utilisateur (conducteur, client) ;
#   "atelier" : informations techniques réservées aux techniciens authentifiés.
# (langue, titre de l'article, famille, niveau d'accès)
SOURCES = [  # Liste des articles à télécharger
    ("fr", "Renault_Clio_IV", "clio_iv", "public"),  # Fiche du véhicule, famille 1
    ("en", "Renault_Clio", "clio_iv", "public"),  # Article anglais (toutes générations, section Clio IV)
    ("fr", "Renault_Mégane_III", "megane_iii", "public"),  # Fiche du véhicule, famille 2
    ("en", "Renault_Mégane", "megane_iii", "public"),  # Article anglais (toutes générations, section Mégane III)
    ("fr", "Moteur_H_Renault-Nissan", "commun", "atelier"),  # Moteurs essence H (dont 1.2 TCe) des deux familles
    ("fr", "Moteur_K_Renault", "commun", "atelier"),  # Moteurs K (dont 1.5 dCi K9K) des deux familles
    ("en", "Renault_K-Type_engine", "commun", "atelier"),  # Article anglais plus détaillé sur le moteur K
    ("fr", "Moteur_Diesel", "commun", "atelier"),  # Principe du moteur Diesel
    ("fr", "Moteur_à_essence", "commun", "atelier"),  # Principe du moteur à essence
    ("fr", "Recirculation_des_gaz_d'échappement", "commun", "atelier"),  # Vanne EGR
    ("fr", "Filtre_à_particules", "commun", "atelier"),  # FAP
    ("en", "Diesel_particulate_filter", "commun", "atelier"),  # FAP (article anglais plus complet)
    ("fr", "Volant_moteur_bimasse", "commun", "atelier"),  # Volant bimasse
    ("en", "Dual-mass_flywheel", "commun", "atelier"),  # Volant bimasse (anglais)
    ("fr", "Turbocompresseur", "commun", "atelier"),  # Turbo
    ("fr", "Injection_(moteur)", "commun", "atelier"),  # Injection
    ("fr", "Injection_directe", "commun", "atelier"),  # Injection directe
    ("fr", "Common_rail", "commun", "atelier"),  # Rampe commune (diesel dCi)
    ("fr", "Calculateur_moteur", "commun", "atelier"),  # Calculateur (ECU)
    ("fr", "On_Board_Diagnostics", "commun", "atelier"),  # Diagnostic embarqué OBD
    ("en", "OBD-II_PIDs", "commun", "atelier"),  # Paramètres OBD-II
    ("fr", "Sonde_lambda", "commun", "atelier"),  # Sonde à oxygène
    ("fr", "Pot_catalytique", "commun", "atelier"),  # Catalyseur
    ("fr", "Bougie_de_préchauffage", "commun", "atelier"),  # Préchauffage diesel
    ("fr", "Bougie_d'allumage", "commun", "atelier"),  # Allumage essence
    ("fr", "Arbre_à_cames", "commun", "atelier"),  # Distribution
    ("fr", "Courroie_de_distribution", "commun", "atelier"),  # Courroie de distribution
    ("fr", "Joint_de_culasse", "commun", "atelier"),  # Joint de culasse
    ("fr", "Embrayage", "commun", "atelier"),  # Embrayage
    ("fr", "Boîte_de_vitesses", "commun", "atelier"),  # Boîte de vitesses
    ("fr", "Alternateur", "commun", "atelier"),  # Alternateur (circuit de charge)
    ("fr", "Démarreur", "commun", "atelier"),  # Démarreur
    ("fr", "Direction_assistée", "commun", "atelier"),  # Direction assistée
    ("fr", "Amortisseur", "commun", "atelier"),  # Suspension
    ("fr", "Frein_à_disque", "commun", "atelier"),  # Freinage
    ("fr", "Filtre_à_huile", "commun", "atelier"),  # Filtre à huile
    ("fr", "Témoin_lumineux", "commun", "public"),  # Voyants du tableau de bord
    ("fr", "Huile_moteur", "commun", "public"),  # Huile moteur
    ("fr", "Vidange", "commun", "public"),  # Vidange
    ("fr", "Liquide_de_refroidissement", "commun", "public"),  # Liquide de refroidissement
    ("fr", "Liquide_de_frein", "commun", "public"),  # Liquide de frein
    ("fr", "Frein_de_stationnement", "commun", "public"),  # Frein à main
    ("fr", "Batterie_automobile", "commun", "public"),  # Batterie
    ("fr", "Pneumatique_(véhicule)", "commun", "public"),  # Pneus
]  # Fin de la liste


def fetch(url: str) -> bytes:  # Télécharge une URL et renvoie son contenu brut
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})  # Requête avec User-Agent
    for attempt in range(4):  # Jusqu'à 4 tentatives
        try:  # Tente le téléchargement
            with urllib.request.urlopen(request, timeout=90) as response:  # Ouvre la connexion (90 s max)
                return response.read()  # Renvoie le contenu
        except urllib.error.HTTPError as error:  # Erreur HTTP
            if error.code != 429 or attempt == 3:  # Si ce n'est pas "trop de requêtes", ou dernière tentative...
                raise  # ... on abandonne
            time.sleep(10 * (attempt + 1))  # Sinon on attend de plus en plus longtemps puis on réessaie
    raise RuntimeError("inaccessible")  # Ne devrait jamais arriver


def page_info(lang: str, title: str) -> dict:  # Récupère le titre exact, la révision et le statut d'homonymie
    params = urllib.parse.urlencode({  # Paramètres de l'API MediaWiki :
        "action": "query", "format": "json", "formatversion": 2, "redirects": 1,  # requête JSON, suit les redirections
        "prop": "revisions|pageprops|info", "rvprop": "ids|timestamp", "inprop": "url", "titles": title,  # révision, propriétés, URL
    })  # Fin des paramètres
    data = json.loads(fetch(f"https://{lang}.wikipedia.org/w/api.php?{params}"))  # Appel de l'API
    page = data["query"]["pages"][0]  # Première (et seule) page renvoyée
    if page.get("missing"):  # Article inexistant
        raise ValueError("article introuvable")  # On signale l'erreur
    if "disambiguation" in page.get("pageprops", {}):  # Page d'homonymie (pas un vrai article)
        raise ValueError("page d'homonymie")  # On signale l'erreur
    revision = page["revisions"][0]  # Dernière révision de l'article
    return {"title": page["title"], "url": page["fullurl"],  # Titre exact et URL publique
            "revision_id": revision["revid"], "revision_date": revision["timestamp"]}  # Version précise téléchargée


def safe_name(lang: str, title: str) -> str:  # Construit un nom de fichier sans caractères problématiques
    keep = "".join(c if c.isalnum() else "_" for c in title)  # Remplace tout ce qui n'est pas lettre/chiffre par "_"
    return f"{lang}_{keep.strip('_')}.pdf"  # Ex. "fr_Renault_Clio_IV.pdf"


def main() -> int:  # Point d'entrée du script ; renvoie le code de sortie
    CORPUS_DIR.mkdir(parents=True, exist_ok=True)  # Crée le dossier du corpus si besoin
    documents, errors = [], []  # Documents collectés et erreurs rencontrées
    for lang, title, family, access in SOURCES:  # Pour chaque article de la liste...
        try:  # Une erreur sur un article ne doit pas arrêter toute la collecte
            info = page_info(lang, title)  # Métadonnées de l'article
            if any(d["url"] == info["url"] for d in documents):  # Redirection vers un article déjà collecté...
                print(f"DOUBLON {lang}:{title} -> {info['title']} (ignoré)")  # ... on le signale
                continue  # ... et on ne le télécharge pas deux fois
            time.sleep(PAUSE_S)  # Pause de politesse
            quoted = urllib.parse.quote(info["title"].replace(" ", "_"), safe="")  # Titre encodé pour l'URL
            pdf = fetch(f"https://{lang}.wikipedia.org/api/rest_v1/page/pdf/{quoted}")  # Téléchargement du PDF
            if not pdf.startswith(b"%PDF"):  # Vérifie qu'on a bien reçu un PDF
                raise ValueError("la réponse n'est pas un PDF")  # Sinon erreur
            filename = safe_name(lang, info["title"])  # Nom du fichier local
            (CORPUS_DIR / filename).write_bytes(pdf)  # Enregistre le PDF
            documents.append({  # Ajoute l'entrée au manifeste :
                "doc_id": filename.removesuffix(".pdf"), "file": filename,  # identifiant et fichier
                "title": info["title"], "language": lang,  # titre et langue
                "family": family, "access": access,  # famille et niveau d'accès
                "source": "Wikipédia", "url": info["url"],  # origine
                "license": "CC BY-SA 4.0", "license_url": "https://creativecommons.org/licenses/by-sa/4.0/deed.fr",  # licence
                "revision_id": info["revision_id"], "revision_date": info["revision_date"],  # version exacte
                "retrieved": date.today().isoformat(),  # date de collecte
            })  # Fin de l'entrée
            print(f"OK   {filename}  ({len(pdf) // 1024} Ko)")  # Affiche la progression
        except Exception as error:  # Erreur sur cet article
            errors.append(f"{lang}:{title} -> {error}")  # On la mémorise
            print(f"ERR  {lang}:{title} -> {error}")  # Et on l'affiche
        time.sleep(PAUSE_S)  # Pause avant l'article suivant
    MANIFEST.write_text(json.dumps({"documents": documents}, ensure_ascii=False, indent=2), encoding="utf-8")  # Écrit le manifeste
    print(f"\n{len(documents)} documents collectés, {len(errors)} erreur(s). Manifeste : {MANIFEST}")  # Bilan
    return 0 if documents else 1  # Code 1 si rien n'a pu être collecté


if __name__ == "__main__":  # Exécuté seulement quand on lance le fichier directement
    sys.exit(main())  # Lance la collecte et renvoie le code de sortie
