"""Construction du graphe LangGraph de l'agent voyage."""

from datetime import date

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_anthropic import ChatAnthropic
from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.memory import InMemorySaver

from .tools import ALL_TOOLS

MODEL_ID = "claude-opus-5-5"

SYSTEM_PROMPT = f"""Tu es un assistant de voyage. Tu aides l'utilisateur à trouver et réserver des vols et des hôtels.
Nous sommes le {date.today().isoformat()}. Réponds en français, de façon concise.

Règles de travail :
- Utilise `search_flights` et `search_hotels` pour trouver des options. Les résultats sont fictifs : présente-les comme tels si on te le demande.
- Quand plusieurs résultats conviennent, ne choisis pas à la place de l'utilisateur : appelle `ask_user` avec une option courte par résultat (compagnie ou nom, horaire, prix), puis attends sa réponse.
- S'il manque une information indispensable (date, ville, nombre de nuits, nom du voyageur), demande-la avec `ask_user` plutôt que de l'inventer.
- Pour réserver, appelle `book_flight` ou `book_hotel`. Ces actions sont soumises à la validation de l'utilisateur, qui peut approuver, modifier les arguments ou refuser.
- Si une réservation est refusée, tiens compte du motif donné et propose une alternative sans relancer la même réservation.
- Après une réservation, donne la référence obtenue et les arguments réellement utilisés (l'utilisateur a pu les modifier).
"""

# Décisions possibles par outil sensible. "respond" (répondre à la place de l'outil)
# n'est pas exposé dans l'UI de ce POC.
INTERRUPT_ON = {
    "book_flight": {"allowed_decisions": ["approve", "edit", "reject"]},
    "book_hotel": {"allowed_decisions": ["approve", "edit", "reject"]},
}


# Options de l'adaptateur ag-ui-langgraph (LangGraphAgent), partagées par le serveur et les tests.
AGUI_AGENT_OPTIONS = {
    # Pas d'événement CUSTOM "on_interrupt" (mode historique) : les interruptions sont
    # transmises uniquement dans RUN_FINISHED.outcome = {type: "interrupt", interrupts: [...]},
    # et le client reprend avec RunAgentInput.resume = [{interruptId, status, payload}].
    "enable_legacy_on_interrupt_event": False,
    "emit_interrupt_outcome": True,
    # Les événements RAW recopient les événements LangChain bruts, y compris la requête
    # HTTP (en-têtes avec la clé API) quand un appel au modèle échoue. Ne jamais les
    # envoyer au navigateur.
    "emit_raw_events": False,
}


def build_model() -> ChatAnthropic:
    return ChatAnthropic(
        model=MODEL_ID,
        max_tokens=16000,
        # Sur Claude Opus 5.5, le thinking adaptatif est toujours actif (il ne peut pas
        # être désactivé) ; "summarized" renvoie un résumé lisible que l'UI peut afficher.
        thinking={"type": "adaptive", "display": "summarized"},
        effort="medium",
        # Repli côté serveur si le modèle décline une requête (stop_reason "refusal").
        betas=["server-side-fallback-2026-07-01"],
        model_kwargs={"fallbacks": "default"},
    )


def build_graph(model: BaseChatModel | None = None, checkpointer=None):
    """Crée l'agent. `model` et `checkpointer` sont injectables pour les tests."""
    return create_agent(
        model=model or build_model(),
        tools=ALL_TOOLS,
        system_prompt=SYSTEM_PROMPT,
        middleware=[HumanInTheLoopMiddleware(interrupt_on=INTERRUPT_ON)],
        checkpointer=checkpointer or InMemorySaver(),
    )
