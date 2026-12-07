"""Codes défauts OBD-II génériques (norme SAE J2012 / ISO 15031-6).

Seuls des codes génériques courants sont listés. Les codes constructeur Renault (DFxxx)
ne sont pas couverts. Les descriptions sont indicatives.
"""
# ↑ Docstring du module : précise la norme suivie et les limites de la base
import re  # Module standard des expressions régulières

CODE_PATTERN = re.compile(r"^[PCBU][0-3][0-9A-F]{3}$")  # Format d'un code OBD-II : une lettre P/C/B/U, un chiffre 0-3, puis 3 caractères hexadécimaux

# code -> (description, système, urgent)
# Dans un code : le 1er chiffre 0/2 = générique (norme), 1/3 = spécifique constructeur ;
# les chiffres suivants identifient le sous-système et le défaut précis.
OBD_CODES: dict[str, tuple[str, str, bool]] = {  # Base de démonstration : code -> (description, système, urgent ?)
    "P0045": ("Circuit de commande du turbocompresseur", "Suralimentation", False),  # Problème électrique de pilotage du turbo
    "P0087": ("Pression de rampe d'injection trop basse", "Alimentation carburant", False),  # Pas assez de pression carburant (pompe, filtre)
    "P0088": ("Pression de rampe d'injection trop élevée", "Alimentation carburant", False),  # Trop de pression carburant (régulateur)
    "P0089": ("Régulateur de pression de carburant : performance", "Alimentation carburant", False),  # Régulateur de pression mal piloté
    "P0093": ("Fuite importante détectée dans le circuit de carburant", "Alimentation carburant", True),  # URGENT : risque d'incendie
    "P0100": ("Débitmètre d'air (MAF) : circuit défaillant", "Admission d'air", False),  # MAF = capteur mesurant l'air entrant
    "P0101": ("Débitmètre d'air (MAF) : plage / performance", "Admission d'air", False),  # Valeurs du débitmètre incohérentes
    "P0110": ("Capteur de température d'air d'admission : circuit", "Admission d'air", False),  # Capteur IAT défaillant
    "P0115": ("Capteur de température du liquide de refroidissement : circuit", "Refroidissement", False),  # Capteur de température moteur
    "P0117": ("Capteur de température du liquide de refroidissement : signal bas", "Refroidissement", False),  # Signal trop faible (court-circuit)
    "P0118": ("Capteur de température du liquide de refroidissement : signal haut", "Refroidissement", False),  # Signal trop fort (circuit ouvert)
    "P0120": ("Capteur de position papillon / pédale : circuit", "Gestion moteur", False),  # Capteur d'accélérateur
    "P0128": ("Température de liquide de refroidissement sous le seuil (thermostat)", "Refroidissement", False),  # Souvent thermostat bloqué ouvert
    "P0130": ("Sonde lambda amont (banc 1, capteur 1) : circuit", "Échappement / dépollution", False),  # Sonde à oxygène avant catalyseur
    "P0133": ("Sonde lambda amont (banc 1, capteur 1) : réponse lente", "Échappement / dépollution", False),  # Sonde lambda vieillissante
    "P0171": ("Mélange trop pauvre (banc 1)", "Gestion moteur", False),  # Trop d'air / pas assez de carburant
    "P0172": ("Mélange trop riche (banc 1)", "Gestion moteur", False),  # Trop de carburant / pas assez d'air
    "P0190": ("Capteur de pression de rampe : circuit", "Alimentation carburant", False),  # Capteur de pression carburant défaillant
    "P0201": ("Injecteur cylindre 1 : circuit", "Injection", False),  # Défaut électrique injecteur n°1
    "P0202": ("Injecteur cylindre 2 : circuit", "Injection", False),  # Défaut électrique injecteur n°2
    "P0203": ("Injecteur cylindre 3 : circuit", "Injection", False),  # Défaut électrique injecteur n°3
    "P0204": ("Injecteur cylindre 4 : circuit", "Injection", False),  # Défaut électrique injecteur n°4
    "P0234": ("Suralimentation excessive (overboost)", "Suralimentation", False),  # Le turbo souffle trop fort
    "P0299": ("Suralimentation insuffisante (underboost)", "Suralimentation", False),  # Le turbo ne souffle pas assez
    "P0300": ("Ratés d'allumage aléatoires / multiples cylindres", "Allumage", True),  # URGENT : peut endommager le catalyseur
    "P0301": ("Ratés d'allumage cylindre 1", "Allumage", True),  # URGENT : ratés sur le cylindre 1
    "P0302": ("Ratés d'allumage cylindre 2", "Allumage", True),  # URGENT : ratés sur le cylindre 2
    "P0303": ("Ratés d'allumage cylindre 3", "Allumage", True),  # URGENT : ratés sur le cylindre 3
    "P0304": ("Ratés d'allumage cylindre 4", "Allumage", True),  # URGENT : ratés sur le cylindre 4
    "P0325": ("Capteur de cliquetis : circuit", "Allumage", False),  # Capteur détectant les détonations anormales
    "P0335": ("Capteur de position vilebrequin : circuit", "Gestion moteur", False),  # Capteur PMH (peut empêcher le démarrage)
    "P0340": ("Capteur de position arbre à cames : circuit", "Gestion moteur", False),  # Capteur de phase moteur
    "P0380": ("Bougies de préchauffage : circuit", "Préchauffage diesel", False),  # Démarrage à froid difficile en diesel
    "P0400": ("Recirculation des gaz d'échappement (EGR) : débit", "Échappement / dépollution", False),  # Vanne EGR mal régulée
    "P0401": ("EGR : débit insuffisant", "Échappement / dépollution", False),  # EGR souvent encrassée
    "P0402": ("EGR : débit excessif", "Échappement / dépollution", False),  # EGR bloquée ouverte
    "P0420": ("Efficacité du catalyseur sous le seuil (banc 1)", "Échappement / dépollution", False),  # Catalyseur usé
    "P0440": ("Système de recyclage des vapeurs d'essence (EVAP) : défaut", "Échappement / dépollution", False),  # Circuit anti-évaporation
    "P0442": ("EVAP : petite fuite détectée", "Échappement / dépollution", False),  # Souvent bouchon de réservoir mal fermé
    "P0455": ("EVAP : fuite importante détectée", "Échappement / dépollution", False),  # Grosse fuite de vapeurs d'essence
    "P0480": ("Commande du motoventilateur 1 : circuit", "Refroidissement", False),  # Ventilateur de radiateur mal piloté
    "P0500": ("Capteur de vitesse véhicule : défaut", "Transmission", False),  # Compteur de vitesse possiblement faux
    "P0505": ("Régulation du ralenti : défaut", "Gestion moteur", False),  # Ralenti instable
    "P0560": ("Tension du réseau de bord : défaut", "Électricité / charge", False),  # Tension batterie anormale
    "P0562": ("Tension du réseau de bord trop basse", "Électricité / charge", False),  # Batterie faible ou alternateur défaillant
    "P0563": ("Tension du réseau de bord trop élevée", "Électricité / charge", False),  # Régulateur d'alternateur défaillant
    "P0571": ("Contacteur de pédale de frein : circuit", "Freinage", False),  # Contacteur des feux stop / régulateur de vitesse
    "P0600": ("Liaison de communication série : défaut", "Électronique", False),  # Problème de communication entre calculateurs
    "P0606": ("Calculateur moteur : défaut interne", "Électronique", False),  # Le calculateur (ECU) lui-même est en défaut
    "P0700": ("Calculateur de boîte de vitesses : défaut signalé", "Transmission", False),  # La boîte auto a enregistré un défaut
    "P0715": ("Capteur de vitesse d'entrée de boîte : circuit", "Transmission", False),  # Capteur de régime d'entrée de boîte
    "P2002": ("Filtre à particules : efficacité sous le seuil", "Échappement / dépollution", False),  # FAP inefficace
    "P2263": ("Système de suralimentation : performance", "Suralimentation", False),  # Turbo peu performant
    "P242F": ("Filtre à particules : colmatage par les cendres", "Échappement / dépollution", False),  # FAP plein de cendres (à remplacer/nettoyer)
    "P2463": ("Filtre à particules : accumulation de suies", "Échappement / dépollution", False),  # FAP plein de suies (régénération nécessaire)
    "U0100": ("Perte de communication avec le calculateur moteur", "Électronique", False),  # Réseau CAN : le calculateur moteur ne répond plus
}  # Fin de la base des codes

SYSTEM_PREFIX = {"P": "Groupe motopropulseur", "C": "Châssis", "B": "Carrosserie", "U": "Réseau de communication"}  # Signification de la 1re lettre d'un code


def parse_codes(raw: str) -> list[str]:  # Transforme une saisie libre en liste de codes
    """Extrait les codes d'une saisie libre ("P0300, p0171 P0420")."""  # Docstring avec un exemple de saisie
    tokens = re.split(r"[\s,;]+", raw.upper())  # Met en majuscules et découpe sur les espaces, virgules ou points-virgules
    return list(dict.fromkeys(t for t in tokens if t))  # Retire les morceaux vides et les doublons, en gardant l'ordre


def explain(code: str) -> dict:  # Renvoie une explication détaillée d'un code OBD-II
    code = code.strip().upper()  # Nettoie le code (espaces, majuscules)
    if not CODE_PATTERN.match(code):  # Si le format est incorrect...
        return {"code": code, "valid": False, "known": False, "description": "Format invalide (attendu : lettre P/C/B/U + 4 caractères, ex. P0300).",  # ... on renvoie une explication d'erreur
                "system": None, "urgent": False}  # ... sans système ni urgence
    if code in OBD_CODES:  # Si le code est dans la base de démonstration...
        description, system, urgent = OBD_CODES[code]  # ... on récupère ses informations
        return {"code": code, "valid": True, "known": True, "description": description, "system": system, "urgent": urgent}  # ... et on les renvoie
    kind = "constructeur" if code[1] in "13" else "générique"  # Sinon : 2e caractère 1 ou 3 = code constructeur, sinon générique
    return {"code": code, "valid": True, "known": False, "system": SYSTEM_PREFIX[code[0]], "urgent": False,  # Code valide mais inconnu : système déduit de la 1re lettre
            "description": f"Code {kind} non répertorié dans la base de démonstration ({SYSTEM_PREFIX[code[0]].lower()})."}  # Description générique
