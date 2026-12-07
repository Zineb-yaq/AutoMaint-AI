"""Catalogue des modèles Renault pris en charge (marque Renault uniquement, pas de Dacia).

Chaque modèle liste ses générations : (nom, année de début, année de fin ou None si encore produite).
Les années sont indicatives (commercialisation en France) et peuvent être ajustées.
"""
# ↑ Docstring du module : décrit le format des données du catalogue

CURRENT_YEAR = 2026  # Année courante, utilisée pour les générations encore produites et la validation de l'année

RENAULT_MODELS: dict[str, list[tuple[str, int, int | None]]] = {  # Dictionnaire : modèle -> liste de (génération, année début, année fin)
    # Citadines
    "Clio": [  # Modèle Clio
        ("Clio I", 1990, 1998), ("Clio II", 1998, 2012), ("Clio III", 2005, 2014),  # Générations I à III
        ("Clio IV", 2012, 2019), ("Clio V", 2019, 2025), ("Clio VI", 2025, None),  # Générations IV à VI (None = toujours produite)
    ],  # Fin de la Clio
    "Twingo": [  # Modèle Twingo
        ("Twingo I", 1993, 2007), ("Twingo II", 2007, 2014), ("Twingo III", 2014, 2024),  # Générations thermiques
        ("Twingo E-Tech électrique", 2026, None),  # Génération électrique
    ],  # Fin de la Twingo
    "Renault 5 E-Tech": [("Renault 5 E-Tech électrique", 2024, None)],  # R5 électrique (une seule génération)
    "Renault 4 E-Tech": [("Renault 4 E-Tech électrique", 2025, None)],  # R4 électrique
    "Zoe": [("Zoe", 2012, 2024)],  # Zoe (électrique)
    "Modus": [("Modus / Grand Modus", 2004, 2012)],  # Modus
    "Twizy": [("Twizy", 2012, 2023)],  # Twizy (quadricycle électrique)
    "Wind": [("Wind", 2010, 2013)],  # Wind (roadster)
    # Compactes et familiales
    "Mégane": [  # Modèle Mégane
        ("Mégane I", 1995, 2003), ("Mégane II", 2002, 2009), ("Mégane III", 2008, 2016),  # Générations I à III
        ("Mégane IV", 2016, 2024), ("Mégane E-Tech électrique", 2022, None),  # Génération IV et version électrique
    ],  # Fin de la Mégane
    "Scénic": [  # Modèle Scénic
        ("Scénic I", 1996, 2003), ("Scénic II / Grand Scénic II", 2003, 2009),  # Générations I et II
        ("Scénic III / Grand Scénic III", 2009, 2016), ("Scénic IV / Grand Scénic IV", 2016, 2022),  # Générations III et IV
        ("Scénic E-Tech électrique", 2024, None),  # Version électrique
    ],  # Fin du Scénic
    "Fluence": [("Fluence / Fluence Z.E.", 2010, 2016)],  # Fluence
    "Laguna": [("Laguna I", 1993, 2001), ("Laguna II", 2001, 2007), ("Laguna III", 2007, 2015)],  # Laguna, 3 générations
    "Talisman": [("Talisman", 2015, 2022)],  # Talisman
    "Vel Satis": [("Vel Satis", 2002, 2009)],  # Vel Satis
    "Espace": [  # Modèle Espace
        ("Espace III", 1997, 2002), ("Espace IV", 2002, 2014),  # Générations III et IV
        ("Espace V", 2015, 2023), ("Espace VI", 2023, None),  # Générations V et VI
    ],  # Fin de l'Espace
    # SUV
    "Captur": [("Captur I", 2013, 2019), ("Captur II", 2019, None)],  # Captur, 2 générations
    "Symbioz": [("Symbioz", 2024, None)],  # Symbioz
    "Arkana": [("Arkana", 2019, None)],  # Arkana
    "Kadjar": [("Kadjar", 2015, 2022)],  # Kadjar
    "Austral": [("Austral", 2022, None)],  # Austral
    "Rafale": [("Rafale", 2024, None)],  # Rafale
    "Koleos": [("Koleos I", 2008, 2015), ("Koleos II", 2016, 2023)],  # Koleos, 2 générations
    # Utilitaires
    "Kangoo": [  # Modèle Kangoo
        ("Kangoo I", 1997, 2009), ("Kangoo II", 2008, 2021),  # Générations I et II
        ("Kangoo III", 2021, None), ("Kangoo E-Tech électrique", 2022, None),  # Génération III et version électrique
    ],  # Fin du Kangoo
    "Express": [("Express Van", 2021, None)],  # Express Van
    "Trafic": [("Trafic I", 1980, 2001), ("Trafic II", 2001, 2014), ("Trafic III", 2014, None)],  # Trafic, 3 générations
    "Master": [("Master II", 1997, 2010), ("Master III", 2010, 2024), ("Master IV", 2024, None)],  # Master, 3 générations
}  # Fin du catalogue

OTHER_MODEL = "Autre Renault"  # Choix spécial pour un modèle Renault absent du catalogue


def generation_label(name: str, start: int, end: int | None) -> str:  # Construit le libellé affiché d'une génération
    return f"{name} ({start}–{end if end else 'aujourd’hui'})"  # Ex. "Clio IV (2012–2019)" ou "Clio VI (2025–aujourd’hui)"


def years_for(start: int, end: int | None) -> list[int]:  # Renvoie la liste des années possibles pour une génération
    return list(range(end or CURRENT_YEAR, start - 1, -1))  # De l'année de fin (ou l'année courante) jusqu'à l'année de début, ordre décroissant


def is_known_model(model: str) -> bool:  # Indique si un nom de modèle est accepté
    key = model.strip().casefold()  # Supprime les espaces et met en minuscules (casefold = comparaison insensible à la casse)
    return key == OTHER_MODEL.casefold() or any(key == m.casefold() for m in RENAULT_MODELS) \
        or key == "megane"  # Accepté si "Autre Renault", si présent dans le catalogue, ou "megane" écrit sans accent
