"""Voyants du tableau de bord : piste associée, contrôles et niveau d'urgence."""  # Docstring du module

# nom affiché -> (piste, contrôles, urgent)
WARNING_LIGHTS: dict[str, tuple[str, list[str], bool]] = {  # Dictionnaire : nom du voyant -> (piste, liste de contrôles, urgent ?)
    "Moteur (orange)": ("Gestion moteur / injection", [  # Voyant moteur orange
        "Lire les codes défauts OBD-II avec un outil compatible."], False),  # Contrôle conseillé ; non urgent
    "Batterie / charge": ("Circuit de charge (alternateur, batterie, courroie)", [  # Voyant batterie
        "Mesurer la tension batterie moteur tournant (environ 13,5 à 14,5 V attendus).",  # Contrôle 1
        "Vérifier l'état et la tension de la courroie d'accessoires."], False),  # Contrôle 2 ; non urgent
    "Pression d'huile (rouge)": ("Lubrification moteur", [  # Voyant pression d'huile rouge
        "S'arrêter dès que possible en sécurité et couper le moteur.",  # Contrôle 1
        "Contrôler le niveau d'huile moteur froid ; ne pas redémarrer si le voyant persiste."], True),  # Contrôle 2 ; URGENT
    "Température moteur (rouge)": ("Refroidissement moteur", [  # Voyant température moteur rouge
        "S'arrêter en sécurité et laisser refroidir ; ne jamais ouvrir le vase d'expansion à chaud.",  # Contrôle 1
        "Rechercher une fuite de liquide de refroidissement."], True),  # Contrôle 2 ; URGENT
    "Freinage (rouge)": ("Système de freinage", [  # Voyant freinage rouge
        "Vérifier le niveau de liquide de frein et le frein de parking.",  # Contrôle 1
        "Ne pas rouler si le freinage semble altéré."], True),  # Contrôle 2 ; URGENT
    "ABS": ("Système ABS / ESP", [  # Voyant ABS
        "Lire les défauts du calculateur ABS ; contrôler les capteurs de roue."], False),  # Contrôle ; non urgent
    "Airbag": ("Sécurité passive (airbags, prétensionneurs)", [  # Voyant airbag
        "Faire lire les défauts du calculateur airbag ; ne pas intervenir soi-même sur le système."], False),  # Contrôle ; non urgent
    "Préchauffage (diesel)": ("Préchauffage diesel", [  # Voyant préchauffage (moteurs diesel)
        "Contrôler les bougies de préchauffage et leur boîtier de commande."], False),  # Contrôle ; non urgent
    "Filtre à particules": ("Filtre à particules (FAP)", [  # Voyant FAP
        "Rouler sur voie rapide si le constructeur le préconise, sinon faire régénérer / contrôler le FAP."], False),  # Contrôle ; non urgent
    "Pression des pneus": ("Pneumatiques", [  # Voyant pression des pneus
        "Contrôler la pression des pneus à froid et rechercher une crevaison."], False),  # Contrôle ; non urgent
    "Direction assistée": ("Direction assistée", [  # Voyant direction assistée
        "Faire contrôler la direction rapidement ; la conduite peut demander plus d'effort."], True),  # Contrôle ; URGENT
    "Service / entretien": ("Entretien périodique", [  # Voyant d'entretien (révision)
        "Consulter le carnet d'entretien et le kilométrage de la dernière révision."], False),  # Contrôle ; non urgent
}  # Fin du dictionnaire des voyants
