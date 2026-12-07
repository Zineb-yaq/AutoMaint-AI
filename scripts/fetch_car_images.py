"""Télécharge une photo libre de droits par génération du catalogue (Wikipédia / Wikimedia Commons).

Pour chaque génération, on cherche l'article Wikipédia correspondant (français puis anglais, puis l'article du modèle),
on récupère son image principale, on vérifie sur Commons que la licence autorise la réutilisation, puis on enregistre
l'image dans frontend/assets/cars/ et ses crédits (auteur, licence, source) dans frontend/assets/cars/cars.json.
Usage : python scripts/fetch_car_images.py
"""  # Docstring du module
import json  # Lecture des réponses de l'API et écriture des crédits
import re  # Nettoyage des noms de fichiers et du HTML des crédits
import sys  # Chemin d'import du projet
import time  # Pause entre les requêtes (politesse envers les serveurs Wikimedia)
import unicodedata  # Suppression des accents dans les noms de fichiers
import urllib.parse  # Encodage des titres dans les URL
import urllib.error  # Erreurs HTTP (code 429 : trop de requêtes)
import urllib.request  # Requêtes HTTP (bibliothèque standard, pas de dépendance)
from pathlib import Path  # Manipulation des chemins

ROOT = Path(__file__).resolve().parents[1]  # Racine du projet
sys.path.insert(0, str(ROOT))  # Permet d'importer le package backend
from backend.vehicles import RENAULT_MODELS  # noqa: E402  # Catalogue des modèles et générations

OUT_DIR = ROOT / "frontend" / "assets" / "cars"  # Dossier des images
HEADERS = {"User-Agent": "AutoMaintAI-student-project/1.0 (educational use)"}  # Identifiant générique demandé par Wikimedia
FREE_LICENSES = ("cc by", "cc-by", "cc0", "public domain", "domaine public", "pd")  # Licences acceptées (réutilisation libre)


def fetch(url: str) -> bytes | None:  # Requête GET avec réessais si le serveur demande de ralentir (429), ou None en cas d'erreur
    for attempt in range(6):  # Jusqu'à 6 tentatives
        try:  # Les erreurs réseau ou 404 ne doivent pas arrêter le script
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=30) as r:  # Requête avec en-tête
                return r.read()  # Contenu brut
        except urllib.error.HTTPError as error:  # Réponse d'erreur HTTP
            if error.code != 429:  # Article absent (404)... :
                return None  # pas de résultat
            time.sleep(5 * (attempt + 1))  # Trop de requêtes : on attend de plus en plus longtemps
        except Exception:  # Réseau...
            return None  # Pas de résultat
    return None  # Toujours limité après 6 tentatives


def get_json(url: str) -> dict | None:  # Requête GET qui renvoie du JSON, ou None
    body = fetch(url)  # Contenu brut
    return json.loads(body) if body else None  # JSON décodé


def slug(text: str) -> str:  # Nom de fichier sans accents ni espaces, ex. "Mégane III" -> "megane-iii"
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()  # Retire les accents
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")  # Minuscules et tirets


def candidates(model: str, generation: str) -> list[tuple[str, str]]:  # Articles à essayer (français puis anglais)
    name = generation.split(" / ")[0].replace(" électrique", "").strip()  # "Scénic II / Grand Scénic II" -> "Scénic II"
    title = f"Renault {name}" if not name.startswith("Renault") else name  # Article de la génération uniquement :
    return [("fr", title), ("en", title)]  # l'article général du modèle montrerait souvent une autre génération


def page_image(lang: str, title: str) -> str | None:  # Nom du fichier image principal d'un article, ou None
    data = get_json(f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(title.replace(' ', '_'))}")  # Résumé de l'article
    image = (data or {}).get("originalimage") or (data or {}).get("thumbnail")  # Image originale, sinon miniature
    if not data or data.get("type") != "standard" or not image:  # Absent, homonymie ou sans image
        return None  # Pas d'image
    path = urllib.parse.urlparse(image["source"]).path  # Chemin de l'URL, sans les paramètres "?utm_..."
    name = urllib.parse.unquote(path.split("/")[-1])  # Dernière partie du chemin
    if "/thumb/" in path:  # Miniature : ".../thumb/a/ab/Original.jpg/3840px-Original.jpg"
        name = urllib.parse.unquote(path.split("/")[-2])  # le nom original est l'avant-dernière partie
    return re.sub(r"^\d+px-", "", name)  # Retire un éventuel préfixe de taille ("3840px-")


def commons_info(filename: str) -> dict | None:  # Infos Commons du fichier (URL redimensionnée, auteur, licence), ou None
    params = urllib.parse.urlencode({"action": "query", "format": "json", "prop": "imageinfo", "titles": f"File:{filename}",  # Requête imageinfo...
                                     "iiprop": "url|extmetadata", "iiurlwidth": 900})  # ... avec une version de 900 px de large
    data = get_json(f"https://commons.wikimedia.org/w/api.php?{params}")  # Appel de l'API Commons
    pages = (data or {}).get("query", {}).get("pages", {})  # Pages renvoyées
    info = next(iter(pages.values()), {}).get("imageinfo")  # Infos du fichier (absent si le fichier n'est pas sur Commons)
    if not info:  # Fichier local à un Wikipédia (souvent non libre) :
        return None  # refusé
    meta = info[0].get("extmetadata", {})  # Métadonnées (auteur, licence)
    licence = meta.get("LicenseShortName", {}).get("value", "")  # Licence courte, ex. "CC BY-SA 4.0"
    if not licence.lower().startswith(FREE_LICENSES):  # Licence non libre :
        return None  # refusé
    author = re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", "Auteur inconnu")).strip()  # Auteur sans balises HTML
    return {"thumb": info[0]["thumburl"], "page": info[0]["descriptionurl"], "license": licence, "author": author[:120]}  # Infos utiles


def main() -> None:  # Parcourt le catalogue et télécharge une image par génération
    OUT_DIR.mkdir(parents=True, exist_ok=True)  # Crée le dossier si besoin
    credits_path = OUT_DIR / "cars.json"  # Fichier des crédits
    credits = json.loads(credits_path.read_text(encoding="utf-8")) if credits_path.exists() else {}  # Reprend un éventuel travail précédent
    for model, gens in RENAULT_MODELS.items():  # Chaque modèle...
        for generation, _, _ in gens:  # ... et chaque génération
            if generation in credits:  # Déjà téléchargée :
                continue  # on passe
            for lang, title in candidates(model, generation):  # Articles candidats
                filename = page_image(lang, title)  # Image principale de l'article
                info = commons_info(filename) if filename else None  # Vérification de la licence
                if not info:  # Pas d'image utilisable :
                    continue  # article suivant
                ext = Path(urllib.parse.urlparse(info["thumb"]).path).suffix.lower() or ".jpg"  # Extension de l'image
                target = OUT_DIR / f"{slug(generation)}{ext}"  # Nom local, ex. clio-iv.jpg
                image = fetch(info["thumb"])  # Téléchargement
                if not image:  # Échec du téléchargement :
                    continue  # article suivant
                target.write_bytes(image)  # Enregistrement
                credits[generation] = {"file": target.name, "article": f"{lang}:{title}", "author": info["author"],  # Crédits
                                       "license": info["license"], "source": info["page"]}  # licence et page Commons
                credits_path.write_text(json.dumps(credits, ensure_ascii=False, indent=1), encoding="utf-8")  # Sauvegarde au fur et à mesure
                print(f"OK   {generation:35} <- {lang}:{title} ({info['license']})", flush=True)  # Suivi
                break  # Génération traitée
            else:  # Aucun candidat n'a donné d'image
                print(f"--   {generation:35} aucune image libre trouvée")  # Suivi
            time.sleep(1.5)  # Politesse envers les serveurs
    credits_path.write_text(json.dumps(credits, ensure_ascii=False, indent=1), encoding="utf-8")  # Sauvegarde des crédits
    print(f"{len(credits)} images -> {OUT_DIR}")  # Bilan


if __name__ == "__main__":  # Exécution directe du script
    main()  # Lance le téléchargement
