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
