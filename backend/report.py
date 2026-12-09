"""Génération du rapport PDF d'un diagnostic."""  # Docstring du module
from fpdf import FPDF  # Bibliothèque fpdf2 qui permet de créer des fichiers PDF

YELLOW = (245, 184, 0)  # Couleur jaune de la charte (rouge, vert, bleu)
DARK = (20, 22, 26)  # Couleur gris très foncé (bandeau, titres)
GREY = (110, 112, 120)  # Couleur grise (textes secondaires)

# Les polices intégrées de fpdf2 sont en latin-1 : on remplace les caractères hors latin-1.
_REPLACEMENTS = {"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "…": "...",  # Apostrophes, guillemets, tirets et points de suspension typographiques
                 "œ": "oe", "Œ": "OE", "•": "-", " ": " ", " ": " "}  # Ligatures, puce, espace fine insécable et espace insécable -> espace simple


def _latin1(text: str) -> str:  # Rend un texte compatible avec l'encodage latin-1
    for src, dst in _REPLACEMENTS.items():  # Pour chaque caractère problématique...
        text = text.replace(src, dst)  # ... on le remplace par son équivalent simple
    return text.encode("latin-1", "replace").decode("latin-1")  # Tout caractère restant hors latin-1 devient "?"


class _Report(FPDF):  # Classe PDF personnalisée (hérite de FPDF) avec en-tête et pied de page
    def header(self):  # Appelée automatiquement en haut de chaque page
        self.set_fill_color(*DARK)  # Couleur de remplissage : gris foncé
        self.rect(0, 0, self.w, 24, "F")  # Bandeau plein de 24 mm sur toute la largeur
        self.set_fill_color(*YELLOW)  # Couleur de remplissage : jaune
        self.rect(0, 24, self.w, 1.5, "F")  # Fine ligne jaune sous le bandeau
        self.set_xy(12, 7)  # Positionne le curseur dans le bandeau
        self.set_text_color(255, 255, 255)  # Texte blanc
        self.set_font("Helvetica", "B", 18)  # Police Helvetica gras, taille 18
        self.cell(0, 10, "AutoMaint ")  # Écrit "AutoMaint "
        self.set_xy(12 + self.get_string_width("AutoMaint "), 7)  # Place le curseur juste après le mot écrit
        self.set_text_color(*YELLOW)  # Texte jaune
        self.cell(0, 10, "AI")  # Écrit "AI" en jaune
        self.set_y(32)  # Descend le curseur sous le bandeau pour le contenu

    def footer(self):  # Appelée automatiquement en bas de chaque page
        self.set_y(-18)  # Place le curseur à 18 mm du bas
        self.set_font("Helvetica", "I", 8)  # Police italique, taille 8
        self.set_text_color(*GREY)  # Texte gris
        self.multi_cell(0, 4, _latin1(  # Texte sur plusieurs lignes si nécessaire :
            "Prototype de démonstration. Résultat indicatif, ne remplace pas l'inspection d'un mécanicien "  # avertissement...
            f"qualifié. Projet académique, non affilié à Renault. Page {self.page_no()}"), align="C")  # ... mention légale et numéro de page, centré

    def section(self, title: str):  # Dessine un titre de section
        self.ln(3)  # Saut vertical de 3 mm
        self.set_font("Helvetica", "B", 12)  # Police gras, taille 12
        self.set_text_color(*DARK)  # Texte gris foncé
        self.set_fill_color(255, 244, 204)  # Fond jaune très pâle
        self.cell(0, 8, _latin1("  " + title.upper()), fill=True, new_x="LMARGIN", new_y="NEXT")  # Bandeau titre en majuscules, puis retour à la ligne
        self.ln(1.5)  # Petit espace après le titre

    def bullet(self, text: str, bold_prefix: str = ""):  # Écrit une ligne à puce, avec un préfixe en gras facultatif
        self.set_text_color(40, 40, 40)  # Texte gris très foncé
        self.set_x(self.l_margin + 3)  # Léger retrait par rapport à la marge gauche
        self.set_font("Helvetica", "", 10.5)  # Police normale, taille 10,5
        content = f"- **{bold_prefix}** {text}" if bold_prefix else f"- {text}"  # Texte avec **...** (gras en syntaxe markdown) si préfixe
        self.multi_cell(0, 5.5, _latin1(content), markdown=True, new_x="LMARGIN", new_y="NEXT")  # Écrit le texte (markdown=True interprète **gras**)


def build_pdf(entry: dict) -> bytes:  # Construit le PDF d'une entrée d'historique et renvoie son contenu binaire
    v, data = entry["vehicle"], entry["data"]  # Infos du véhicule et résultat du diagnostic
    pdf = _Report()  # Crée le document avec notre classe personnalisée
    pdf.set_auto_page_break(auto=True, margin=22)  # Saut de page automatique à 22 mm du bas (place pour le pied de page)
    pdf.add_page()  # Ajoute la première page (déclenche header())

    pdf.set_font("Helvetica", "B", 15)  # Police gras, taille 15
    pdf.set_text_color(*DARK)  # Texte foncé
    pdf.cell(0, 8, _latin1("Rapport de pré-diagnostic"), new_x="LMARGIN", new_y="NEXT")  # Titre principal du rapport
    pdf.set_font("Helvetica", "", 9.5)  # Police normale, taille 9,5
    pdf.set_text_color(*GREY)  # Texte gris
    pdf.cell(0, 6, _latin1(f"Établi le {entry['timestamp']}"), new_x="LMARGIN", new_y="NEXT")  # Date du diagnostic

    pdf.section("Véhicule")  # Section "Véhicule"
    name = v.get("generation") or v.get("model")  # Génération si connue, sinon modèle, sinon rien
    pdf.bullet(f"Renault {name}" if name else "Non précisé (diagnostic général)", "Modèle :")  # Modèle du véhicule
    if v.get("year"):  # Si l'année est connue...
        pdf.bullet(str(v["year"]), "Année :")  # ... on l'affiche
    pdf.bullet(f"{v['mileage_km']:,} km".replace(",", " "), "Kilométrage :")  # Kilométrage avec séparateur de milliers (ex. 80 000 km)

    pdf.section("Symptômes décrits")  # Section "Symptômes décrits"
    pdf.set_font("Helvetica", "", 10.5)  # Police normale
    pdf.set_text_color(40, 40, 40)  # Texte foncé
    pdf.multi_cell(0, 5.5, _latin1(entry["symptoms"]), new_x="LMARGIN", new_y="NEXT")  # Texte saisi par l'utilisateur
    if entry.get("lights"):  # Si des voyants étaient sélectionnés...
        pdf.bullet(", ".join(entry["lights"]), "Voyants allumés :")  # ... on les liste

    if data.get("codes"):  # Si des codes OBD ont été fournis...
        pdf.section("Codes défauts OBD-II")  # ... section "Codes défauts OBD-II"
        for c in data["codes"]:  # Pour chaque code...
            pdf.bullet(c["description"], f"{c['code']} :")  # ... le code en gras suivi de sa description

    pdf.section(f"Niveau d'urgence : {data['urgency']}")  # Section affichant le niveau d'urgence dans son titre
    pdf.set_font("Helvetica", "B" if data["urgency"] == "élevée" else "", 10.5)  # Gras si urgence élevée, normal sinon
    pdf.set_text_color(200, 40, 40) if data["urgency"] == "élevée" else pdf.set_text_color(40, 40, 40)  # Rouge si urgent, gris foncé sinon
    pdf.multi_cell(0, 5.5, _latin1(data["warning"]), new_x="LMARGIN", new_y="NEXT")  # Message d'avertissement

    pdf.section("Pistes à examiner")  # Section "Pistes à examiner"
    for h in data["hypotheses"]:  # Pour chaque piste...
        pdf.bullet(h)  # ... une ligne à puce

    pdf.section("Contrôles recommandés")  # Section "Contrôles recommandés"
    for c in data["checks"]:  # Pour chaque contrôle...
        pdf.bullet(c)  # ... une ligne à puce

    if data.get("known_issues"):  # S'il y a des pannes connues pour la génération...
        pdf.section("Pannes connues sur ce modèle (à vérifier)")  # ... section dédiée
        for issue in data["known_issues"]:  # Pour chaque panne connue...
            pdf.bullet(issue["issue"], "[Correspond aux symptômes]" if issue["matches_symptoms"] else "")  # ... avec mention en gras si elle correspond
        fuel = data.get("fuel") or {}  # Motorisation utilisée pour filtrer les pannes
        if fuel.get("value"):  # Si elle est connue...
            pdf.bullet(f"Pannes filtrées pour la motorisation {fuel['label']} ({fuel['source']}).")  # ... on l'indique

    pdf.ln(2)  # Petit espace
    pdf.set_font("Helvetica", "I", 8.5)  # Police italique, petite taille
    pdf.set_text_color(*GREY)  # Texte gris
    pdf.multi_cell(0, 4.5, _latin1(f"Méthode : {data['method']}"))  # Description de la méthode utilisée
    return bytes(pdf.output())  # Génère le PDF et renvoie ses octets (pour le bouton de téléchargement)
