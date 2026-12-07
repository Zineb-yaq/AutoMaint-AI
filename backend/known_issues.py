"""Pannes fréquemment signalées par génération Renault.

Base de démonstration construite à partir de problèmes largement rapportés (forums, presse auto).
Ce ne sont PAS des données constructeur : chaque entrée est une piste à vérifier.
À compléter et sourcer en phase 2 de la feuille de route.
"""
# ↑ Docstring du module : explique l'origine (non officielle) des données

# générations -> liste de (problème, mots-clés de symptômes associés, motorisation concernée)
# Chaque constante ci-dessous est un tuple (description de la panne, mots-clés qui la déclenchent, motorisation).
# Motorisation : "essence", "diesel" ou None (panne commune à toutes les motorisations).
# Les mots-clés sont écrits sans accents car les symptômes sont normalisés avant comparaison.
_TCE_12 = ("Moteur 1.2 TCe 115/120/130 (2012–2016 env.) : surconsommation d'huile pouvant mener à la casse moteur",  # Panne : moteur essence 1.2 TCe
           ("huile", "consomm", "fumee bleue", "claquement", "perte de puissance"), "essence")  # Mots-clés associés ; moteur essence
_DCI_15_EGR = ("Moteur 1.5 dCi : encrassement de la vanne EGR",  # Panne : vanne EGR encrassée (diesel)
               ("perte de puissance", "voyant moteur", "fumee noire", "a-coup", "mode degrade"), "diesel")  # Mots-clés associés ; moteur diesel
_DCI_15_BIELLE = ("Moteur 1.5 dCi (premières versions) : usure des coussinets de bielle",  # Panne : coussinets de bielle
                  ("claquement", "bruit moteur", "cognement", "pression d'huile"), "diesel")  # Mots-clés associés ; moteur diesel
_INJECTEURS = ("Moteur 1.5 dCi : injecteurs défaillants (fumée, démarrage difficile, ratés)",  # Panne : injecteurs diesel
               ("demarr", "fumee", "rate", "a-coup", "injecteur"), "diesel")  # Mots-clés associés ; moteur diesel
_FAP = ("Diesel récent : colmatage du filtre à particules en usage urbain",  # Panne : filtre à particules bouché
        ("fap", "filtre a particules", "perte de puissance", "mode degrade"), "diesel")  # Mots-clés associés ; moteur diesel
_BIMASSE = ("Volant moteur bimasse usé (vibrations, bruit à l'embrayage)",  # Panne : volant moteur bimasse
            ("vibration", "embray", "claquement", "bruit au ralenti"), None)  # Mots-clés associés ; toutes motorisations
_CARTE = ("Lecteur de carte mains libres / démarrage défaillant",  # Panne : lecteur de carte Renault
          ("carte", "demarr", "badge", "ne demarre pas"), None)  # Mots-clés associés ; toutes motorisations

KNOWN_ISSUES: dict[str, list[tuple[str, tuple[str, ...], str | None]]] = {  # Dictionnaire : nom de génération -> liste des pannes connues
    "Clio III": [_DCI_15_BIELLE, _INJECTEURS, _CARTE],  # Pannes connues de la Clio III
    "Clio IV": [_TCE_12, _DCI_15_EGR, _FAP],  # Pannes connues de la Clio IV
    "Mégane II": [_DCI_15_BIELLE, _INJECTEURS, _CARTE],  # Pannes connues de la Mégane II
    "Mégane III": [_TCE_12, _DCI_15_EGR, _BIMASSE, _FAP],  # Pannes connues de la Mégane III
    "Mégane IV": [_TCE_12, _FAP],  # Pannes connues de la Mégane IV
    "Scénic II / Grand Scénic II": [_DCI_15_BIELLE, _INJECTEURS, _CARTE,  # Pannes connues du Scénic II...
        ("Frein de parking électrique défaillant", ("frein a main", "frein de parking"), None)],  # ... plus une panne spécifique définie directement ici
    "Scénic III / Grand Scénic III": [_TCE_12, _DCI_15_EGR, _BIMASSE],  # Pannes connues du Scénic III
    "Captur I": [_TCE_12, _DCI_15_EGR,  # Pannes connues du Captur I...
        ("Système multimédia R-Link : écran figé ou redémarrages", ("ecran", "gps", "multimedia", "r-link"), None)],  # ... plus le multimédia R-Link
    "Kadjar": [_TCE_12, _FAP],  # Pannes connues du Kadjar
    "Kangoo II": [_TCE_12, _DCI_15_EGR, _INJECTEURS],  # Pannes connues du Kangoo II
    "Laguna II": [("Nombreux défauts électroniques (carte, calculateurs, faisceaux)", ("electrique", "carte", "voyant"), None),  # Laguna II : électronique
                  ("Moteur 1.9 dCi : turbo et injecteurs fragiles", ("turbo", "sifflement", "perte de puissance", "fumee"), "diesel")],  # Laguna II : moteur 1.9 dCi
    "Espace IV": [("Défauts électroniques et électriques fréquents", ("electrique", "voyant", "carte"), None),  # Espace IV : électronique
                  ("Moteur 2.2 dCi : fiabilité du turbo et de la culasse", ("turbo", "surchauffe", "perte de puissance"), "diesel")],  # Espace IV : moteur 2.2 dCi
    "Zoe": [("Batterie 12 V faible empêchant la mise en route", ("demarr", "batterie", "ne demarre pas"), None),  # Zoe : batterie 12 V
            ("Défauts de charge (borne, chargeur embarqué)", ("charge", "recharge", "borne"), None)],  # Zoe : problèmes de recharge
}  # Fin du dictionnaire des pannes connues


def issues_for(generation: str | None, normalized_symptoms: str, fuel: str | None = None) -> list[dict]:  # Pannes connues d'une génération
    """Renvoie les pannes de la génération ; si la motorisation est connue, écarte celles d'une autre motorisation."""  # Docstring
    if not generation:  # Si aucune génération n'est précisée...
        return []  # ... il n'y a aucune panne connue à proposer
    return [{"issue": issue, "fuel": issue_fuel,  # Description et motorisation concernée...
             "matches_symptoms": any(k in normalized_symptoms for k in keywords)}  # ... + True si un mot-clé est dans les symptômes
            for issue, keywords, issue_fuel in KNOWN_ISSUES.get(generation, [])  # Pannes de la génération (liste vide si absente de la base)
            if fuel is None or issue_fuel is None or issue_fuel == fuel]  # Motorisation inconnue, panne commune, ou même motorisation
