"""Moteur de démonstration, non validé pour le diagnostic réel."""  # Docstring du module : rappelle que c'est un prototype
import unicodedata  # Module standard pour manipuler les caractères Unicode (utilisé pour retirer les accents)

from backend.known_issues import issues_for  # Fonction qui renvoie les pannes connues d'une génération de véhicule
from backend.obd import explain  # Fonction qui traduit un code défaut OBD-II en description lisible
from backend.warning_lights import WARNING_LIGHTS  # Dictionnaire des voyants du tableau de bord et de leurs pistes


def normalize(value: str) -> str:  # Normalise un texte pour faciliter la recherche de mots-clés
    text = unicodedata.normalize("NFKD", value.lower())  # Met en minuscules puis décompose les lettres accentuées (é -> e + accent)
    return "".join(c for c in text if not unicodedata.combining(c))  # Supprime les accents séparés et recolle le texte


def analyze(symptoms: str, codes: list[str] | None = None, lights: list[str] | None = None,  # Fonction principale d'analyse : symptômes, codes OBD, voyants...
            generation: str | None = None) -> dict:  # ... et génération du véhicule ; renvoie un dictionnaire de résultats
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

    known = issues_for(generation, normalize(symptoms))  # Récupère les pannes connues de la génération, avec correspondance aux symptômes
    for issue in known:  # Parcourt chaque panne connue
        if issue["matches_symptoms"]:  # Si les symptômes décrits correspondent à cette panne...
            hypotheses.append(f"Panne connue sur {generation} : {issue['issue']}")  # ... on l'ajoute comme piste

    if not hypotheses:  # Si aucune piste n'a été trouvée nulle part...
        hypotheses.append("Symptômes insuffisamment caractérisés")  # ... on l'indique clairement
        checks.append("Effectuer une inspection en atelier et une lecture des codes défauts.")  # ... et on conseille une inspection

    result.update({  # Met à jour le dictionnaire de résultat avec les informations finales
        "hypotheses": list(dict.fromkeys(hypotheses)),  # Pistes sans doublons (dict.fromkeys conserve l'ordre d'apparition)
        "checks": list(dict.fromkeys(checks)),  # Contrôles sans doublons
        "codes": explained,  # Détail de chaque code OBD expliqué
        "known_issues": known,  # Liste des pannes connues pour la génération
        "urgency": "élevée" if urgent else "à évaluer",  # Niveau d'urgence final
        "warning": URGENT_WARNING if urgent else NORMAL_WARNING,  # Message d'avertissement adapté à l'urgence
    })  # Fin de la mise à jour
    return result  # Renvoie le résultat complet


URGENT_WARNING = ("Ne pas poursuivre la conduite avant une évaluation professionnelle "  # Message affiché en cas d'urgence (début)...
                  "si un symptôme compromet la sécurité.")  # ... suite (les deux chaînes sont concaténées automatiquement)
NORMAL_WARNING = "Résultat indicatif à confirmer par un professionnel qualifié."  # Message affiché quand il n'y a pas d'urgence


def _analyze_symptoms(symptoms: str, has_other_inputs: bool = False) -> dict:  # Analyse du texte seul (le "_" indique une fonction interne)
    text = normalize(symptoms)  # Texte en minuscules et sans accents pour comparer avec les mots-clés
    urgent = any(word in text for word in (  # True si au moins un mot-clé d'urgence apparaît dans le texte :
        "fumee", "incendie", "frein ne fonctionne", "plus de frein",  # fumée, feu, freins hors service
        "pedale de frein molle", "surchauffe", "temperature rouge",  # pédale molle, surchauffe moteur
        "fuite de carburant", "odeur d'essence",  # risques liés au carburant
    ))  # Fin de la liste des mots-clés urgents
    cases = [  # Règles : (mots-clés déclencheurs, piste, contrôles recommandés)
        (("demarr", "batterie"), "Circuit de démarrage ou batterie", [  # Règle démarrage / batterie ("demarr" couvre démarrer, démarrage...)
            "Mesurer la tension de batterie avec un équipement adapté.",  # Contrôle 1
            "Contrôler les connexions et rechercher les codes défauts." ]),  # Contrôle 2
        (("frein", "abs"), "Système de freinage", [  # Règle freinage
            "Ne pas utiliser le véhicule si le freinage semble compromis.",  # Contrôle 1
            "Faire examiner le circuit de freinage par un professionnel." ]),  # Contrôle 2
        (("chauff", "temperature", "liquide de refroidissement"), "Refroidissement moteur", [  # Règle refroidissement
            "Si le moteur surchauffe, s'arrêter dans un endroit sûr et couper le moteur.",  # Contrôle 1
            "Ne jamais ouvrir le bouchon du circuit à chaud." ]),  # Contrôle 2
        (("pneu", "vibration", "pression"), "Pneumatiques ou trains roulants", [  # Règle pneus / suspension
            "Vérifier visuellement l'état et la pression des pneus à froid.",  # Contrôle 1
            "Faire contrôler les roues et la suspension en atelier." ]),  # Contrôle 2
        (("voyant moteur", "perte de puissance", "injection"), "Gestion moteur / injection", [  # Règle gestion moteur
            "Lire les codes défauts OBD-II avec un outil compatible.",  # Contrôle 1
            "Comparer les données mesurées aux instructions du constructeur." ]),  # Contrôle 2
    ]  # Fin des règles
    matches = [ (title, checks) for words, title, checks in cases if any(w in text for w in words)]  # Garde les règles dont au moins un mot-clé est présent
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
