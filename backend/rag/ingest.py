"""Ingestion documentaire (livrable L1.2) : extraction du texte des PDF et découpage en passages.

Chaque passage reste dans une seule page, afin que la citation « document, page » soit exacte.
"""
# ↑ Docstring du module
import json  # Lecture du manifeste et écriture des passages
import re  # Expressions régulières pour nettoyer le texte
from pathlib import Path  # Manipulation des chemins

import pymupdf as fitz  # PyMuPDF : lecture des PDF (alias "fitz", nom historique de la bibliothèque)

from backend.rag.config import CHUNKS_PATH, CORPUS_DIR, MANIFEST_PATH  # Emplacements des fichiers

CHUNK_SIZE = 1200  # Taille cible d'un passage, en caractères (environ 250 à 300 mots)
CHUNK_OVERLAP = 200  # Chevauchement entre deux passages consécutifs, pour ne pas couper une idée en deux
MIN_CHUNK = 120  # Un passage plus court est ignoré (titres isolés, numéros de page...)
METADATA_KEYS = ("doc_id", "title", "language", "family", "access", "url", "license", "revision_id", "revision_date")  # Métadonnées recopiées dans chaque passage


def clean(text: str) -> str:  # Nettoie le texte extrait d'une page
    text = text.replace("­", "")  # Supprime les traits d'union conditionnels (césure invisible)
    text = re.sub(r"-\n(?=[a-zà-ÿ])", "", text)  # Recolle les mots coupés en fin de ligne ("moteu-\nr" -> "moteur")
    text = re.sub(r"[ \t]+", " ", text)  # Réduit les suites d'espaces à un seul
    text = re.sub(r"\n{3,}", "\n\n", text)  # Limite les lignes vides consécutives
    return text.strip()  # Retire les espaces en début et fin


def is_useful(text: str) -> bool:  # Écarte les passages sans contenu exploitable (listes de liens, références...)
    if len(text) < MIN_CHUNK:  # Trop court
        return False  # Inutile
    letters = sum(c.isalpha() for c in text)  # Nombre de lettres
    links = text.count("http") + text.count("www.")  # Nombre de liens
    return letters / len(text) > 0.55 and links <= 3  # Utile si majoritairement du texte et peu de liens


def split_page(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:  # Découpe le texte d'une page en passages
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n|\n(?=[A-ZÀ-Ý])", text) if p.strip()]  # Coupe sur les paragraphes et les débuts de phrase en majuscule
    chunks, current = [], ""  # Passages terminés et passage en cours
    for paragraph in paragraphs:  # Pour chaque paragraphe
        paragraph = paragraph.replace("\n", " ")  # Remet le paragraphe sur une ligne
        while len(paragraph) > size:  # Paragraphe trop long : on le coupe à la fin d'une phrase si possible
            cut = paragraph.rfind(". ", 0, size)  # Dernière fin de phrase avant la limite
            cut = cut + 1 if cut > size // 2 else size  # Si elle est trop tôt, on coupe à la limite
            if current:  # Termine le passage en cours avant
                chunks.append(current)  # Ajoute le passage
                current = ""  # Repart à vide
            chunks.append(paragraph[:cut].strip())  # Ajoute le morceau
            paragraph = paragraph[max(cut - overlap, 1):].strip()  # Continue avec la suite (avec chevauchement)
        if len(current) + len(paragraph) + 1 <= size:  # Le paragraphe tient dans le passage en cours
            current = f"{current} {paragraph}".strip()  # On l'ajoute
        else:  # Sinon
            chunks.append(current)  # On termine le passage en cours
            tail = current[-overlap:]  # Fin du passage précédent, reprise pour le chevauchement
            tail = tail[tail.find(" ") + 1:] if " " in tail else tail  # Commence la reprise sur un mot entier
            current = f"{tail} {paragraph}".strip()  # Nouveau passage : reprise + paragraphe
    if current:  # Dernier passage
        chunks.append(current)  # On l'ajoute
    return [c for c in chunks if c]  # Retire les passages vides


def page_text(page: "fitz.Page") -> tuple[str, bool]:  # Texte d'une page ; renvoie aussi True si l'OCR a été utilisé
    text = page.get_text("text")  # Extraction du texte natif du PDF
    if text.strip() or not page.get_images():  # Il y a du texte, ou pas d'image à lire : pas besoin d'OCR
        return text, False  # Texte natif
    try:  # Page scannée : OCR local, seulement si Tesseract est installé sur la machine
        return page.get_textpage_ocr(language="fra+eng", full=True).extractText(), True  # Texte reconnu par OCR
    except Exception:  # Tesseract absent ou erreur d'OCR
        return "", False  # Page ignorée


def load_manifest(path: Path = MANIFEST_PATH) -> list[dict]:  # Lit la liste des documents du corpus
    return json.loads(path.read_text(encoding="utf-8"))["documents"]  # Liste des entrées du manifeste


def extract_chunks(manifest: list[dict], corpus_dir: Path = CORPUS_DIR) -> tuple[list[dict], dict]:  # Extrait tous les passages du corpus
    chunks, stats = [], {"documents": 0, "pages": 0, "ocr_pages": 0, "chunks": 0, "skipped": 0}  # Passages et statistiques
    for doc in manifest:  # Pour chaque document
        with fitz.open(corpus_dir / doc["file"]) as pdf:  # Ouvre le PDF (fermé automatiquement)
            stats["documents"] += 1  # Compte le document
            for page_number, page in enumerate(pdf, start=1):  # Pour chaque page (numérotée à partir de 1)
                text, used_ocr = page_text(page)  # Texte de la page
                stats["pages"] += 1  # Compte la page
                stats["ocr_pages"] += used_ocr  # Compte les pages passées à l'OCR
                for index, passage in enumerate(split_page(clean(text))):  # Pour chaque passage de la page
                    if not is_useful(passage):  # Passage inutile...
                        stats["skipped"] += 1  # ... compté comme ignoré
                        continue  # ... et écarté
                    chunks.append({  # Passage avec ses métadonnées :
                        "chunk_id": f"{doc['doc_id']}:p{page_number}:{index}",  # identifiant unique
                        "page": page_number, "text": passage,  # page et texte
                        **{key: doc.get(key) for key in METADATA_KEYS},  # métadonnées du document
                    })  # Fin du passage
    stats["chunks"] = len(chunks)  # Nombre total de passages
    return chunks, stats  # Renvoie les passages et les statistiques


def save_chunks(chunks: list[dict], path: Path = CHUNKS_PATH) -> None:  # Enregistre les passages (utile pour inspecter l'ingestion)
    path.parent.mkdir(parents=True, exist_ok=True)  # Crée le dossier si besoin
    with path.open("w", encoding="utf-8") as file:  # Ouvre le fichier en écriture
        for chunk in chunks:  # Pour chaque passage
            file.write(json.dumps(chunk, ensure_ascii=False) + "\n")  # Une ligne JSON par passage
