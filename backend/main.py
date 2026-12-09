from datetime import datetime  # Date et heure, pour dater le rapport PDF
from pathlib import Path  # Manipulation des chemins de fichiers

from typing import Literal  # Type "une valeur parmi une liste fixe"

from fastapi import FastAPI, Header, HTTPException  # Framework web de l'API, lecture d'en-têtes HTTP, erreurs HTTP
from fastapi.responses import FileResponse, Response  # Réponses spéciales : fichier sur disque, ou contenu binaire brut
from fastapi.staticfiles import StaticFiles  # Sert les fichiers de l'interface (HTML, CSS, JS, images)
from pydantic import BaseModel, Field, field_validator  # Outils de validation des données reçues par l'API
from backend.diagnosis import analyze  # Moteur de diagnostic (analyse des symptômes, codes, voyants)
from backend.obd import CODE_PATTERN  # Expression régulière qui vérifie le format d'un code OBD-II
from backend.rag.access import allowed_access, role_for  # Droits d'accès aux documents
from backend.report import build_pdf  # Génération du rapport PDF
from backend.warning_lights import WARNING_LIGHTS  # Liste des voyants reconnus
from backend.vehicles import CURRENT_YEAR, RENAULT_MODELS, OTHER_MODEL, is_known_model  # Catalogue Renault et fonctions associées

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"  # Dossier de l'interface web (index.html, style.css, app.js)
ASSETS_DIR = FRONTEND_DIR / "assets"  # Dossier des images (logo, fond d'écran)
BACKGROUND_CANDIDATES = ("background.jpg", "background.jpeg", "background.png", "background.webp")  # Noms acceptés pour l'image de fond

app = FastAPI(title="AutoMaint AI API", version="0.2.0")  # Crée l'application FastAPI (titre et version visibles dans /docs)


@app.middleware("http")  # Exécuté pour chaque requête
async def no_stale_frontend(request, call_next):  # Empêche le navigateur de garder une ancienne version de l'interface
    response = await call_next(request)  # Réponse normale
    if request.url.path == "/" or request.url.path.endswith((".html", ".js", ".css")):  # Fichiers de l'interface
        response.headers["Cache-Control"] = "no-cache"  # Le navigateur revérifie à chaque chargement (sans retélécharger si rien n'a changé)
    return response  # Renvoie la réponse


class DiagnosticRequest(BaseModel):  # Modèle décrivant le corps JSON attendu par la route /diagnose
    model: str | None = Field(default=None, max_length=100)  # Modèle Renault (facultatif : sans modèle, diagnostic général)
    generation: str | None = Field(default=None, max_length=100)  # Génération (facultative)
    year: int | None = Field(default=None, ge=1980, le=CURRENT_YEAR + 1)  # Année (facultative, entre 1980 et l'année prochaine)
    mileage_km: int = Field(ge=0, le=2_000_000)  # Kilométrage (obligatoire, entre 0 et 2 millions de km)
    fuel: Literal["essence", "diesel", "hybride", "electrique"] | None = None  # Motorisation (facultative : sinon déduite des symptômes)
    symptoms: str = Field(min_length=10, max_length=5000)  # Description des symptômes (10 à 5000 caractères)
    codes: list[str] = Field(default_factory=list, max_length=20)  # Codes OBD-II (liste vide par défaut, 20 maximum)
    warning_lights: list[str] = Field(default_factory=list, max_length=len(WARNING_LIGHTS))  # Voyants allumés (au plus le nombre de voyants existants)

    @field_validator("codes")  # Validation personnalisée appliquée au champ "codes"
    @classmethod  # Les validateurs Pydantic sont des méthodes de classe
    def validate_codes(cls, value: list[str]) -> list[str]:  # Reçoit la liste brute des codes
        codes = list(dict.fromkeys(c.strip().upper() for c in value if c.strip()))  # Nettoie (espaces, majuscules), ignore les vides, retire les doublons
        invalid = [c for c in codes if not CODE_PATTERN.match(c)]  # Liste les codes qui ne respectent pas le format (ex. P0300)
        if invalid:  # S'il y a au moins un code invalide...
            raise ValueError(f"Codes OBD-II invalides : {', '.join(invalid)} (format attendu : P0300).")  # ... on rejette la requête (erreur 422)
        return codes  # Sinon on renvoie la liste nettoyée

    @field_validator("warning_lights")  # Validation personnalisée du champ "warning_lights"
    @classmethod  # Méthode de classe
    def validate_lights(cls, value: list[str]) -> list[str]:  # Reçoit la liste des voyants
        unknown = [v for v in value if v not in WARNING_LIGHTS]  # Repère les voyants qui n'existent pas dans la base
        if unknown:  # S'il y en a...
            raise ValueError(f"Voyants inconnus : {', '.join(unknown)}")  # ... on rejette la requête
        return value  # Sinon on garde la liste telle quelle

    @field_validator("model")  # Validation personnalisée du champ "model"
    @classmethod  # Méthode de classe
    def validate_renault_model(cls, value: str | None) -> str | None:  # Reçoit le nom du modèle (ou rien)
        if value is None or not value.strip():  # Modèle non précisé :
            return None  # diagnostic général (sans pannes connues de modèle)
        if not is_known_model(value):  # Si ce n'est pas un modèle Renault du catalogue...
            raise ValueError("Seuls les modèles Renault prévus sont acceptés.")  # ... on refuse (ex. Dacia)
        return value.strip()  # Sinon on renvoie le nom sans espaces superflus


class ReportRequest(DiagnosticRequest):  # Même contenu qu'une demande de diagnostic (hérite de tous ses champs et validations)...
    timestamp: str | None = Field(default=None, max_length=40)  # ... plus la date affichée du diagnostic (facultative)


class AskRequest(BaseModel):  # Corps JSON attendu par la route /ask (assistant documentaire)
    question: str = Field(min_length=5, max_length=1000)  # Question technique (5 à 1000 caractères)
    family: Literal["clio_iv", "megane_iii"] | None = None  # Famille de véhicule pour restreindre la recherche (facultatif)


def rag_pipeline():  # Renvoie la chaîne RAG, ou une erreur 503 claire si l'index n'est pas prêt
    from backend.rag.chain import get_pipeline  # Import différé : le modèle d'embeddings n'est chargé qu'à la première question
    from backend.rag.config import COLLECTION  # Nom de la collection Qdrant
    try:  # La construction peut échouer (index absent, base verrouillée...)
        pipeline = get_pipeline()  # Chaîne RAG (créée une seule fois)
        if not pipeline.client.collection_exists(COLLECTION):  # Index pas encore construit
            raise RuntimeError("index absent")  # Traité ci-dessous
        return pipeline  # Chaîne prête
    except Exception as error:  # Toute erreur de préparation
        raise HTTPException(status_code=503, detail="Index documentaire indisponible. Construisez-le avec : "  # Message explicite...
                            f"python scripts/build_index.py ({error})") from error  # ... avec la cause


def run_diagnosis(request: DiagnosticRequest) -> dict:  # Lance le diagnostic et ajoute les infos du véhicule
    result = analyze(request.symptoms, codes=request.codes, lights=request.warning_lights,  # Appelle le moteur de diagnostic...
                     generation=request.generation, fuel=request.fuel)  # ... avec la génération et la motorisation déclarée
    vehicle = {"model": request.model, "generation": request.generation,  # Regroupe les infos du véhicule...
               "year": request.year, "mileage_km": request.mileage_km}  # ... (année et kilométrage)
    return {"vehicle": vehicle, **result}  # Infos véhicule + tous les champs du résultat (** déplie le dictionnaire)


@app.get("/health")  # Route GET /health : vérifie que l'API fonctionne
def health():  # Fonction appelée pour cette route
    return {"status": "ok", "version": app.version}  # Réponse JSON simple avec la version de l'API


@app.get("/models")  # Route GET /models : renvoie le catalogue des modèles
def models():  # Fonction appelée pour cette route
    return {name: [{"name": g, "start": s, "end": e} for g, s, e in gens] for name, gens in RENAULT_MODELS.items()}  # Convertit les tuples (nom, début, fin) en objets JSON


@app.get("/config")  # Route GET /config : constantes utiles à l'interface
def config():  # Fonction appelée pour cette route
    return {"current_year": CURRENT_YEAR, "other_model": OTHER_MODEL}  # Année courante et libellé "Autre Renault"


@app.get("/warning-lights")  # Route GET /warning-lights : renvoie la liste des voyants
def warning_lights():  # Fonction appelée pour cette route
    return list(WARNING_LIGHTS)  # Liste des noms de voyants (les clés du dictionnaire)


@app.post("/diagnose")  # Route POST /diagnose : lance un diagnostic
def diagnose(request: DiagnosticRequest):  # FastAPI valide automatiquement le JSON reçu avec DiagnosticRequest
    return run_diagnosis(request)  # Renvoie le résultat en JSON


@app.post("/report")  # Route POST /report : génère le rapport PDF d'un diagnostic
def report(request: ReportRequest):  # Le diagnostic est recalculé côté serveur : on ne fait pas confiance à un résultat envoyé par le navigateur
    data = run_diagnosis(request)  # Recalcule le diagnostic à partir des mêmes données
    entry = {  # Prépare les informations attendues par build_pdf :
        "timestamp": request.timestamp or datetime.now().strftime("%d/%m/%Y à %H:%M"),  # date fournie, ou date actuelle
        "vehicle": data["vehicle"], "symptoms": request.symptoms,  # véhicule et symptômes
        "lights": request.warning_lights, "data": data,  # voyants et résultat complet
    }  # Fin des informations du rapport
    return Response(content=build_pdf(entry), media_type="application/pdf")  # Renvoie le PDF (le navigateur le télécharge)


@app.post("/ask")  # Route POST /ask : question documentaire (RAG) avec réponse citée
def ask(request: AskRequest, x_access_token: str | None = Header(default=None)):  # Le jeton éventuel arrive dans l'en-tête X-Access-Token
    role = role_for(x_access_token)  # Rôle déterminé côté serveur : "public" ou "atelier"
    return rag_pipeline().answer(request.question, role=role, family=request.family)  # Recherche filtrée + génération


@app.get("/documents")  # Route GET /documents : documents du corpus visibles par l'utilisateur
def documents(x_access_token: str | None = Header(default=None)):  # Même contrôle d'accès que /ask
    from backend.rag.index import get_client, list_documents  # Client Qdrant et liste des documents indexés
    role = role_for(x_access_token)  # Rôle de l'utilisateur
    return {"role": role, "documents": list_documents(get_client(), allowed_access(role))}  # Documents autorisés uniquement (liste vide si index absent)


@app.get("/background-image")  # Route GET /background-image : image de fond facultative
def background_image():  # Fonction appelée pour cette route
    for name in BACKGROUND_CANDIDATES:  # Teste chaque nom d'image possible
        path = ASSETS_DIR / name  # Chemin complet du fichier candidat
        if path.exists():  # Si le fichier existe...
            return FileResponse(path)  # ... on l'envoie
    raise HTTPException(status_code=404)  # Sinon : erreur 404, le CSS affiche alors le dégradé de secours


app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")  # Sert l'interface à la racine "/" (index.html) ; placé en dernier pour ne pas masquer les routes de l'API
