"""Moteur de démonstration, non validé pour le diagnostic réel."""  # Docstring du module : rappelle que c'est un prototype
import re  # Recherche de mots entiers (évite "sce" dans "descente")
import unicodedata  # Module standard pour manipuler les caractères Unicode (utilisé pour retirer les accents)

from backend.known_issues import issues_for  # Fonction qui renvoie les pannes connues d'une génération de véhicule
from backend.obd import explain  # Fonction qui traduit un code défaut OBD-II en description lisible
from backend.warning_lights import WARNING_LIGHTS  # Dictionnaire des voyants du tableau de bord et de leurs pistes


def normalize(value: str) -> str:  # Normalise un texte pour faciliter la recherche de mots-clés
    text = unicodedata.normalize("NFKD", value.lower())  # Met en minuscules puis décompose les lettres accentuées (é -> e + accent)
    return "".join(c for c in text if not unicodedata.combining(c))  # Supprime les accents séparés et recolle le texte


DIESEL_HINTS = ("diesel", "dci", "gazole", "gasoil", "fap", "filtre a particules", "prechauffage", "fumee noire", "adblue")  # Indices d'un moteur diesel
PETROL_HINTS = ("essence", "tce", "sce", "sans plomb", "sp95", "sp98", "e85", "bougie d'allumage", "bougies d'allumage")  # Indices d'un moteur essence
DIESEL_LIGHTS = ("Préchauffage (diesel)", "Filtre à particules")  # Voyants propres au diesel
DIESEL_CODES = ("P0380", "P0670", "P2002", "P2452", "P2453", "P2463")  # Codes OBD propres au diesel (préchauffage, FAP)
FUEL_LABELS = {"essence": "essence", "diesel": "diesel", "hybride": "hybride (essence)", "electrique": "électrique"}  # Libellés affichés


def has_word(text: str, words: tuple[str, ...]) -> bool:  # Vrai si l'un des mots (ou groupes de mots) apparaît en entier dans le texte
    return any(re.search(rf"(?<![a-z]){re.escape(w)}(?![a-z])", text) for w in words)  # Pas de lettre collée avant/après ("1.5dci" reconnu, "descente" non)


def resolve_fuel(declared: str | None, symptoms: str, codes: list[str], lights: list[str]) -> dict:  # Motorisation à utiliser
    """Motorisation déclarée par l'utilisateur, sinon déduite d'indices sans ambiguïté (sinon : inconnue)."""  # Docstring
    if declared:  # Déclarée dans le formulaire : elle prime
        return {"value": declared, "label": FUEL_LABELS.get(declared, declared), "source": "déclarée"}  # Motorisation déclarée
    text = normalize(symptoms)  # Symptômes sans accents ni majuscules
    diesel = has_word(text, DIESEL_HINTS) or any(l in DIESEL_LIGHTS for l in lights) or any(c in DIESEL_CODES for c in codes)  # Indices diesel
    petrol = has_word(text, PETROL_HINTS)  # Indices essence
    if diesel == petrol:  # Aucun indice, ou indices contradictoires :
        return {"value": None, "label": "non précisée", "source": None}  # on ne devine pas
    value = "diesel" if diesel else "essence"  # Un seul type d'indice
    return {"value": value, "label": value, "source": "déduite"}  # Motorisation déduite


def issue_fuel(fuel: str | None) -> str | None:  # Motorisation utilisée pour filtrer les pannes connues
    return {"hybride": "essence", "electrique": "electrique"}.get(fuel, fuel)  # Les hybrides Renault (E-Tech) sont à essence


def analyze(symptoms: str, codes: list[str] | None = None, lights: list[str] | None = None,  # Fonction principale d'analyse : symptômes, codes OBD, voyants...
            generation: str | None = None, fuel: str | None = None) -> dict:  # ... génération et motorisation déclarée ; renvoie un dictionnaire de résultats
    """Analyse les symptômes, puis complète avec les codes OBD, les voyants et les pannes connues."""  # Docstring de la fonction
    result = _analyze_symptoms(symptoms, has_other_inputs=bool(codes or lights))  # Première analyse basée uniquement sur le texte des symptômes

    hypotheses, checks = result["hypotheses"], result["checks"]  # Récupère les listes de pistes et de contrôles (on va les compléter)
    urgent = result["urgency"] == "élevée"  # Booléen : True si les symptômes seuls indiquent déjà une urgence

    explained = [explain(c) for c in (codes or [])]  # Traduit chaque code OBD saisi (liste vide si aucun code)
    for item in explained:  # Parcourt chaque code expliqué
        if item["known"]:  # Si le code fait partie de la base de démonstration...
            hypotheses.append(f"{item['system']} (code {item['code']})")  # ... on ajoute le système concerné comme piste
        urgent = urgent or item["urgent"]  # Le diagnostic devient urgent si au moins un code est marqué urgent
    if explained:  # Si au moins un code a été fourni...
        checks.append("Effacer les codes après réparation, puis vérifier qu'ils ne réapparaissent pas.")  # ... on ajoute un contrôle général

    for light in lights or []:  # Parcourt chaque voyant sélectionné (liste vide si aucun)
        if light in WARNING_LIGHTS:  # Ne traite que les voyants connus
            title, light_checks, light_urgent = WARNING_LIGHTS[light]  # Décompose : piste, contrôles conseillés, urgence
            hypotheses.append(f"{title} (voyant {light.lower()})")  # Ajoute la piste associée au voyant
            checks.extend(light_checks)  # Ajoute tous les contrôles associés au voyant
            urgent = urgent or light_urgent  # Le diagnostic devient urgent si le voyant est urgent (ex. huile rouge)

    engine = resolve_fuel(fuel, symptoms, codes or [], lights or [])  # Motorisation déclarée ou déduite
    known = issues_for(generation, normalize(symptoms), issue_fuel(engine["value"]))  # Pannes connues compatibles avec la motorisation
    for issue in known:  # Parcourt chaque panne connue
        if issue["matches_symptoms"]:  # Si les symptômes décrits correspondent à cette panne...
            hypotheses.append(f"Panne connue sur {generation} : {issue['issue']}")  # ... on l'ajoute comme piste

    vague = "Symptômes insuffisamment caractérisés"  # Piste générique ajoutée quand aucune règle de texte ne correspond
    if vague in hypotheses and len(hypotheses) > 1:  # Une panne connue, un code ou un voyant a quand même donné une piste :
        hypotheses.remove(vague)  # la mention "insuffisamment caractérisés" serait contradictoire
    if not hypotheses:  # Si aucune piste n'a été trouvée nulle part...
        hypotheses.append("Symptômes insuffisamment caractérisés")  # ... on l'indique clairement
        checks.append("Effectuer une inspection en atelier et une lecture des codes défauts.")  # ... et on conseille une inspection

    result.update({  # Met à jour le dictionnaire de résultat avec les informations finales
        "hypotheses": list(dict.fromkeys(hypotheses)),  # Pistes sans doublons (dict.fromkeys conserve l'ordre d'apparition)
        "checks": list(dict.fromkeys(checks)),  # Contrôles sans doublons
        "codes": explained,  # Détail de chaque code OBD expliqué
        "known_issues": known,  # Liste des pannes connues pour la génération (compatibles avec la motorisation)
        "fuel": engine,  # Motorisation utilisée et son origine (déclarée, déduite ou inconnue)
        "urgency": "élevée" if urgent else "à évaluer",  # Niveau d'urgence final
        "warning": URGENT_WARNING if urgent else NORMAL_WARNING,  # Message d'avertissement adapté à l'urgence
    })  # Fin de la mise à jour
    return result  # Renvoie le résultat complet


URGENT_WARNING = ("Ne pas poursuivre la conduite avant une évaluation professionnelle "  # Message affiché en cas d'urgence (début)...
                  "si un symptôme compromet la sécurité.")  # ... suite (les deux chaînes sont concaténées automatiquement)
NORMAL_WARNING = "Résultat indicatif à confirmer par un professionnel qualifié."  # Message affiché quand il n'y a pas d'urgence


def _analyze_symptoms(symptoms: str, has_other_inputs: bool = False) -> dict:  # Analyse du texte seul (le "_" indique une fonction interne)
    text = normalize(symptoms)  # Texte en minuscules et sans accents pour comparer avec les mots-clés
    smoke = re.search(r"fumee(?!s? (noire|bleue))", text)  # Fumée inquiétante (capot, habitacle, blanche...) ; noire ou bleue à l'échappement = piste moteur, pas une urgence
    brakes = re.search(r"pedale(s)? de frein.{0,25}(molle|enfonce)|freine mal|ne freine (plus|pas)|freinage (faible|inefficace)", text)  # Freinage altéré, formulé librement
    urgent = bool(smoke) or bool(brakes) or any(word in text for word in (  # True si fumée inquiétante, freinage altéré ou mot-clé d'urgence :
        "incendie", "flamme", "frein ne fonctionne", "plus de frein",  # feu, freins hors service
        "pedale de frein molle", "surchauffe", "temperature rouge",  # pédale molle, surchauffe moteur
        "fuite de carburant", "odeur d'essence",  # risques liés au carburant
    ))  # Fin de la liste des mots-clés urgents
    cases = [  # Règles : (mots-clés déclencheurs, piste, contrôles recommandés)
        (("ne demarre", "demarre mal", "demarre difficilement", "demarrage difficile", "difficile a demarrer",  # Règle démarrage / batterie :
          "ne veut pas demarrer", "demarreur", "batterie"), "Circuit de démarrage ou batterie", [  # un problème de démarrage, pas le simple mot "démarrage"
            "Mesurer la tension de batterie avec un équipement adapté.",  # Contrôle 1
            "Contrôler les connexions et rechercher les codes défauts." ]),  # Contrôle 2
        (("frein", "abs"), "Système de freinage", [  # Règle freinage
            "Ne pas utiliser le véhicule si le freinage semble compromis.",  # Contrôle 1
            "Faire examiner le circuit de freinage par un professionnel." ]),  # Contrôle 2
        (("chauff", "temperature", "liquide de refroidissement"), "Refroidissement moteur", [  # Règle refroidissement
            "Si le moteur surchauffe, s'arrêter dans un endroit sûr et couper le moteur.",  # Contrôle 1
            "Ne jamais ouvrir le bouchon du circuit à chaud." ]),  # Contrôle 2
        (("pneu", "crevaison", "vibration", "vibre"), "Pneumatiques ou trains roulants", [  # Règle pneus / suspension ("vibration" seulement hors contexte d'embrayage, voir plus bas)
            "Vérifier visuellement l'état et la pression des pneus à froid.",  # Contrôle 1
            "Faire contrôler les roues et la suspension en atelier." ]),  # Contrôle 2
        (("embray", "patine", "pedale d'embrayage", "passage des vitesses", "boite de vitesse"), "Embrayage / transmission", [  # Règle embrayage
            "Faire contrôler l'embrayage et le volant moteur (bimasse sur la plupart des diesels).",  # Contrôle 1
            "Noter quand le bruit ou la vibration apparaît : au démarrage, à l'embrayage, au ralenti." ]),  # Contrôle 2
        (("voyant moteur", "perte de puissance", "injection"), "Gestion moteur / injection", [  # Règle gestion moteur
            "Lire les codes défauts OBD-II avec un outil compatible.",  # Contrôle 1
            "Comparer les données mesurées aux instructions du constructeur." ]),  # Contrôle 2
    ]  # Fin des règles
    drivetrain = any(w in text for w in ("embray", "ralenti", "au demarrage", "moteur"))  # Vibrations liées au moteur ou à l'embrayage, pas aux roues
    def triggered(words: tuple[str, ...]) -> bool:  # Une règle se déclenche si au moins un de ses mots-clés est présent...
        found = [w for w in words if w in text]  # Mots-clés présents
        return bool(found) and not (set(found) <= {"vibration", "vibre"} and drivetrain)  # ... sauf des vibrations seules venant du moteur ou de l'embrayage
    matches = [(title, checks) for words, title, checks in cases if triggered(words)]  # Garde les règles déclenchées
    if not matches and not has_other_inputs:  # Aucune règle trouvée ET ni code ni voyant fourni...
        matches = [("Symptômes insuffisamment caractérisés", [  # ... on renvoie une piste générique
            "Préciser le contexte : démarrage, vitesse, bruit, voyants et conditions d'apparition.",  # Conseil 1
            "Effectuer une inspection en atelier et une lecture des codes défauts si approprié." ])]  # Conseil 2
    hypotheses = [title for title, _ in matches]  # Liste des pistes trouvées
    checks = list(dict.fromkeys(check for _, group in matches for check in group))  # Aplatit tous les contrôles en une liste sans doublons
    return {  # Renvoie le résultat partiel de l'analyse textuelle
        "hypotheses": hypotheses,  # Pistes
        "checks": checks,  # Contrôles recommandés
        "urgency": "élevée" if urgent else "à évaluer",  # Niveau d'urgence d'après le texte
        "warning": ("Ne pas poursuivre la conduite avant une évaluation professionnelle si un symptôme compromet la sécurité."  # Message si urgent
                    if urgent else "Résultat indicatif à confirmer par un professionnel qualifié."),  # Message sinon
        "method": "Règles de mots-clés, codes OBD-II, voyants et pannes connues (prototype, sans modèle IA)",  # Description de la méthode utilisée
    }  # Fin du dictionnaire
