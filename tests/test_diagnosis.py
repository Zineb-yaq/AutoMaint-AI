from backend.diagnosis import analyze  # Fonction de diagnostic à tester


def test_battery_symptoms():  # Test : des symptômes de batterie doivent donner la bonne piste
    result = analyze("La batterie semble faible et le moteur démarre mal")  # Lance l'analyse avec un texte parlant de batterie
    assert "Circuit de démarrage ou batterie" in result["hypotheses"]  # Vérifie que la piste batterie est proposée


def test_brake_warning():  # Test : un problème de freins doit être jugé urgent
    result = analyze("La pédale de frein molle et la voiture ne freine pas")  # Texte contenant "pédale de frein molle"
    assert result["urgency"] == "élevée"  # Vérifie que l'urgence est élevée


def test_unknown_symptom():  # Test : un symptôme inconnu donne quand même une réponse
    result = analyze("Un bruit étrange seulement sur route pavée")  # Texte ne correspondant à aucune règle
    assert result["hypotheses"]  # Vérifie que la liste des pistes n'est pas vide


def test_reject_non_renault_model():  # Test : l'API refuse un modèle non Renault
    import pytest  # Framework de test (pour pytest.raises)
    from pydantic import ValidationError  # Exception levée quand la validation échoue
    from backend.main import DiagnosticRequest  # Modèle de requête de l'API
    with pytest.raises(ValidationError):  # Le bloc suivant doit lever une ValidationError...
        DiagnosticRequest(model="Dacia Sandero", mileage_km=50000, symptoms="Le moteur ne démarre pas")  # ... car Dacia n'est pas accepté


def test_accept_new_renault_models():  # Test : un modèle Renault récent est accepté
    from backend.main import DiagnosticRequest  # Modèle de requête de l'API
    req = DiagnosticRequest(model="Austral", generation="Austral", year=2024,  # Crée une requête pour un Austral 2024...
                            mileage_km=20000, symptoms="Voyant moteur allumé au démarrage")  # ... avec kilométrage et symptômes
    assert req.model == "Austral"  # Vérifie que la requête est valide et le modèle conservé


def test_all_catalog_models_accepted():  # Test : tous les modèles du catalogue sont acceptés
    from backend.vehicles import RENAULT_MODELS, is_known_model  # Catalogue et fonction de vérification
    assert all(is_known_model(m) for m in RENAULT_MODELS)  # Chaque modèle du catalogue doit être reconnu
    assert not is_known_model("Dacia Duster")  # Un modèle Dacia ne doit pas l'être


def test_obd_codes_explained_and_urgent():  # Test : les codes OBD sont expliqués et l'urgence propagée
    result = analyze("Le moteur tremble au ralenti", codes=["P0301", "P0420"])  # Analyse avec un code de ratés (urgent) et un code catalyseur
    codes = {c["code"]: c for c in result["codes"]}  # Transforme la liste en dictionnaire code -> détail
    assert "cylindre 1" in codes["P0301"]["description"]  # Vérifie la description du P0301
    assert result["urgency"] == "élevée"  # P0301 est urgent, donc le diagnostic aussi


def test_unknown_but_valid_code():  # Test : un code valide mais absent de la base
    from backend.obd import explain  # Fonction d'explication des codes
    item = explain("P1234")  # Code au bon format mais non répertorié
    assert item["valid"] and "non répertorié" in item["description"]  # Doit être valide avec une mention "non répertorié"
    assert not explain("XYZ").get("valid")  # Un format incorrect doit être marqué invalide


def test_invalid_code_rejected_by_api():  # Test : l'API refuse un code OBD mal formé
    import pytest  # Framework de test
    from pydantic import ValidationError  # Exception de validation
    from backend.main import DiagnosticRequest  # Modèle de requête de l'API
    with pytest.raises(ValidationError):  # Le bloc suivant doit lever une erreur...
        DiagnosticRequest(model="Clio", mileage_km=1000, symptoms="Le moteur ne démarre pas", codes=["ABC"])  # ... car "ABC" n'est pas un code valide


def test_red_oil_light_is_urgent():  # Test : le voyant d'huile rouge rend le diagnostic urgent
    result = analyze("Un voyant s'est allumé en roulant", lights=["Pression d'huile (rouge)"])  # Analyse avec le voyant huile
    assert result["urgency"] == "élevée"  # Vérifie l'urgence élevée
    assert any("Lubrification" in h for h in result["hypotheses"])  # Vérifie que la piste "Lubrification" apparaît


def test_known_issue_matches_symptoms():  # Test : une panne connue est détectée à partir des symptômes
    result = analyze("Ma voiture consomme beaucoup d'huile", generation="Clio IV")  # Surconsommation d'huile sur une Clio IV
    assert any("1.2 TCe" in h for h in result["hypotheses"])  # La panne du moteur 1.2 TCe doit être proposée
    assert result["known_issues"]  # La liste des pannes connues ne doit pas être vide


def test_diesel_symptoms_exclude_petrol_issues():  # Test : des symptômes de diesel n'activent pas une panne de moteur essence
    result = analyze("Fumée noire à l'accélération, perte de puissance et voyant moteur allumé.",  # Cas réel testé dans l'interface
                     codes=["P0401", "P2002"], generation="Mégane III")  # Mégane III avec codes EGR et FAP
    assert result["fuel"] == {"value": "diesel", "label": "diesel", "source": "déduite"}  # Motorisation déduite des indices
    assert not any("1.2 TCe" in k["issue"] for k in result["known_issues"])  # La panne essence 1.2 TCe est écartée
    assert any("vanne EGR" in h for h in result["hypotheses"])  # La panne diesel EGR reste proposée


def test_exhaust_smoke_is_not_urgent_but_hood_smoke_is():  # Test : fumée noire/bleue à l'échappement ≠ fumée sous le capot
    assert analyze("Fumée noire à l'accélération et perte de puissance")["urgency"] == "à évaluer"  # Piste moteur, pas d'urgence
    assert analyze("Fumées bleues au démarrage le matin")["urgency"] == "à évaluer"  # Consommation d'huile, pas d'urgence
    assert analyze("De la fumée sort du capot en roulant")["urgency"] == "élevée"  # Risque d'incendie : urgent
    assert analyze("Fumée blanche épaisse et le niveau de liquide baisse")["urgency"] == "élevée"  # Joint de culasse possible : urgent


def test_clutch_vibrations_point_to_transmission_not_tyres():  # Test : vibrations à l'embrayage ≠ problème de pneus
    clutch = analyze("Fortes vibrations quand j'embraye et bruit au ralenti.", generation="Mégane III")  # Cas testé dans l'interface
    assert "Embrayage / transmission" in clutch["hypotheses"]  # Piste embrayage
    assert not any("Pneumatiques" in h for h in clutch["hypotheses"])  # Pas de piste pneus
    assert any(k["matches_symptoms"] and "bimasse" in k["issue"] for k in clutch["known_issues"])  # Panne connue du bimasse
    wheel = analyze("Le volant vibre à 110 km/h sur autoroute")  # Vibrations liées aux roues
    assert "Pneumatiques ou trains roulants" in wheel["hypotheses"]  # Piste pneus conservée


def test_known_issue_removes_vague_hypothesis():  # Test : pas de "insuffisamment caractérisés" quand une panne connue correspond
    result = analyze("La voiture refuse la recharge sur la borne.", generation="Zoe")  # Seule la panne connue correspond
    assert "Symptômes insuffisamment caractérisés" not in result["hypotheses"]  # Pas de mention contradictoire
    assert any("Défauts de charge" in h for h in result["hypotheses"])  # La panne connue est proposée


def test_word_demarrage_alone_does_not_suggest_starting_problem():  # Test : "au démarrage" / "redémarre" ≠ panne de démarrage
    assert "Circuit de démarrage ou batterie" not in analyze("Fumées bleues au démarrage le matin.")["hypotheses"]  # Simple contexte
    assert "Circuit de démarrage ou batterie" not in analyze("Le GPS redémarre tout seul.")["hypotheses"]  # Autre sens du mot
    assert "Circuit de démarrage ou batterie" in analyze("La voiture ne démarre pas le matin.")["hypotheses"]  # Vraie panne de démarrage


def test_oil_pressure_does_not_suggest_tyres():  # Test : "pression d'huile" ne déclenche plus la piste pneumatiques
    result = analyze("Le voyant de pression d'huile clignote au ralenti")  # Pression d'huile
    assert not any("Pneumatiques" in h for h in result["hypotheses"])  # Pas de piste pneus


def test_declared_fuel_wins_and_unknown_fuel_keeps_all():  # Test : la motorisation déclarée prime ; sans indice, rien n'est écarté
    petrol = analyze("Perte de puissance en côte", generation="Mégane III", fuel="essence")  # Essence déclarée
    assert petrol["fuel"]["source"] == "déclarée"  # Origine indiquée
    assert all(k["fuel"] in (None, "essence") for k in petrol["known_issues"])  # Aucune panne diesel
    unknown = analyze("Perte de puissance en descente", generation="Mégane III")  # Aucun indice ("sce" dans "descente" ne compte pas)
    assert unknown["fuel"]["value"] is None  # On ne devine pas
    assert {k["fuel"] for k in unknown["known_issues"]} == {"essence", "diesel", None}  # Toutes les pannes de la génération


def test_api_accepts_fuel_and_rejects_unknown_value():  # Test : la route /diagnose transmet la motorisation et valide sa valeur
    from fastapi.testclient import TestClient  # Client de test
    from backend.main import app  # Application FastAPI
    client = TestClient(app)  # Client
    body = {"model": "Mégane", "generation": "Mégane III", "mileage_km": 140000, "symptoms": "Perte de puissance et voyant moteur"}  # Demande
    assert client.post("/diagnose", json={**body, "fuel": "diesel"}).json()["fuel"]["source"] == "déclarée"  # Motorisation transmise
    assert client.post("/diagnose", json={**body, "fuel": "kerosene"}).status_code == 422  # Valeur inconnue refusée


def test_general_diagnosis_without_model():  # Test : un pré-diagnostic est possible sans choisir de modèle
    from fastapi.testclient import TestClient  # Client de test
    from backend.main import app  # Application FastAPI
    client = TestClient(app)  # Client
    body = {"mileage_km": 120000, "symptoms": "La pédale de frein est molle et la voiture freine mal."}  # Aucun modèle, génération ni année
    result = client.post("/diagnose", json=body)  # Diagnostic général
    assert result.status_code == 200  # Accepté
    data = result.json()  # Résultat
    assert data["vehicle"]["model"] is None and data["known_issues"] == []  # Pas de véhicule, donc pas de pannes connues
    assert data["urgency"] == "élevée"  # Les règles générales s'appliquent quand même
    assert client.post("/diagnose", json={**body, "model": ""}).json()["vehicle"]["model"] is None  # Modèle vide = non précisé
    pdf = client.post("/report", json={**body, "timestamp": "09/12/2026 à 10:00"})  # Rapport sans modèle
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")  # PDF généré


def test_api_serves_interface_and_pdf():  # Test : FastAPI sert la page web et génère le rapport PDF
    from fastapi.testclient import TestClient  # Client de test qui simule un navigateur
    from backend.main import app  # Application FastAPI
    client = TestClient(app)  # Crée le client de test
    page = client.get("/")  # Demande la page d'accueil
    assert page.status_code == 200 and "AutoMaint" in page.text  # La page index.html doit être servie
    assert client.get("/health").json()["status"] == "ok"  # Les routes de l'API restent accessibles malgré le montage de l'interface
    body = {"model": "Clio", "generation": "Clio IV", "year": 2015, "mileage_km": 90000,  # Demande de rapport...
            "symptoms": "Le moteur consomme beaucoup d'huile", "timestamp": "07/12/2026 à 10:00"}  # ... avec symptômes et date
    pdf = client.post("/report", json=body)  # Demande le PDF
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")  # La réponse doit être un vrai fichier PDF
