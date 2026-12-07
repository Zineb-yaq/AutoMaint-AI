"""Droits d'accès aux documents : le filtrage est fait côté serveur, jamais dans le navigateur."""  # Docstring du module
import hmac  # Comparaison de jetons en temps constant (évite de deviner un jeton caractère par caractère)

from backend.rag import config  # Paramètres (jeton atelier)

ROLE_ACCESS = {"public": ["public"], "atelier": ["public", "atelier"]}  # Niveaux de documents visibles par rôle


def role_for(token: str | None) -> str:  # Détermine le rôle de l'utilisateur à partir de son jeton
    if token and config.ATELIER_TOKEN and hmac.compare_digest(token, config.ATELIER_TOKEN):  # Jeton fourni, configuré et correct...
        return "atelier"  # ... technicien d'atelier
    return "public"  # Sinon : utilisateur public (aucun jeton, ou jeton faux)


def allowed_access(role: str) -> list[str]:  # Niveaux d'accès autorisés pour un rôle
    return ROLE_ACCESS.get(role, ["public"])  # Rôle inconnu = droits minimaux
