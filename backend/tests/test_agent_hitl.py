"""Tests du flux human-in-the-loop, sans UI.

Les tests hors-ligne utilisent un faux modèle scripté (aucun appel réseau) :
ils valident le câblage LangGraph (interruptions / reprises) et le contrat AG-UI
(RUN_FINISHED.outcome + RunAgentInput.resume). Le test marqué `live` appelle le
vrai Claude et est sauté sans identifiants.
"""

import json
import os
import uuid
from typing import Any

import pytest
from ag_ui.core import EventType, RunAgentInput, UserMessage
from ag_ui_langgraph import LangGraphAgent
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, ToolMessage
from langchain_core.outputs import ChatGenerationChunk
from langgraph.types import Command

from app.agent import AGUI_AGENT_OPTIONS, build_graph


class ScriptedChatModel(GenericFakeChatModel):
    """Faux modèle qui renvoie une suite de messages prédéfinis et accepte bind_tools.

    `_stream` est surchargé car celui de GenericFakeChatModel ne transmet pas les
    tool_calls ; or ag-ui-langgraph exécute le graphe en streaming.
    """

    def bind_tools(self, tools: Any, **kwargs: Any):
        return self

    def _stream(self, messages, stop=None, run_manager=None, **kwargs):
        message = next(self.messages)
        yield ChatGenerationChunk(
            message=AIMessageChunk(
                content=message.content,
                id=message.id,
                tool_call_chunks=[
                    {"name": tc["name"], "args": json.dumps(tc["args"]), "id": tc["id"], "index": i}
                    for i, tc in enumerate(message.tool_calls)
                ],
            )
        )


def scripted(*messages: AIMessage) -> ScriptedChatModel:
    return ScriptedChatModel(messages=iter(messages))


def tool_call(name: str, args: dict, call_id: str) -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": call_id}])


def config() -> dict:
    return {"configurable": {"thread_id": str(uuid.uuid4())}}


def tool_messages(state: dict) -> list[ToolMessage]:
    return [m for m in state["messages"] if isinstance(m, ToolMessage)]


# --- LangGraph : interruptions et reprises -----------------------------------


def test_book_flight_interrupts_then_edit_is_applied():
    graph = build_graph(
        scripted(
            tool_call("book_flight", {"flight_id": "FL1234", "passenger_name": "Jean Dupont"}, "call_1"),
            AIMessage(content="Réservé."),
        )
    )
    cfg = config()

    result = graph.invoke({"messages": [{"role": "user", "content": "Réserve FL1234"}]}, cfg)

    (pending,) = result["__interrupt__"]
    request = pending.value
    assert request["action_requests"][0]["name"] == "book_flight"
    assert request["review_configs"][0]["allowed_decisions"] == ["approve", "edit", "reject"]

    edited = {"flight_id": "FL1234", "passenger_name": "Marie Curie"}
    result = graph.invoke(
        Command(resume={"decisions": [{"type": "edit", "edited_action": {"name": "book_flight", "args": edited}}]}),
        cfg,
    )

    (booking,) = tool_messages(result)
    # Le middleware préfixe le résultat d'une note indiquant que l'humain a modifié l'appel.
    assert booking.content.startswith("Note: a human reviewer replaced this tool call")
    payload = json.loads(booking.content.split("Tool response:\n", 1)[1])
    assert payload["passenger_name"] == "Marie Curie"
    assert payload["status"] == "confirmed"
    assert "__interrupt__" not in result


def test_reject_does_not_run_the_tool():
    graph = build_graph(
        scripted(
            tool_call("book_hotel", {"hotel_id": "HT1000", "guest_name": "Jean", "nights": 3}, "call_1"),
            AIMessage(content="D'accord, je cherche autre chose."),
        )
    )
    cfg = config()
    graph.invoke({"messages": [{"role": "user", "content": "Réserve HT1000"}]}, cfg)

    result = graph.invoke(Command(resume={"decisions": [{"type": "reject", "message": "Trop cher"}]}), cfg)

    (rejection,) = tool_messages(result)
    assert rejection.status == "error"
    assert "Trop cher" in rejection.content
    assert "confirmed" not in rejection.content


def test_ask_user_interrupts_and_returns_answer():
    graph = build_graph(
        scripted(
            tool_call("ask_user", {"question": "Quel vol ?", "options": ["FL1", "FL2"]}, "call_1"),
            AIMessage(content="Noté."),
        )
    )
    cfg = config()

    result = graph.invoke({"messages": [{"role": "user", "content": "Trouve un vol"}]}, cfg)
    (pending,) = result["__interrupt__"]
    assert pending.value == {"type": "choice", "question": "Quel vol ?", "options": ["FL1", "FL2"], "allow_free_text": True}

    result = graph.invoke(Command(resume={"answer": "FL2"}), cfg)
    (answer,) = tool_messages(result)
    assert answer.content == "FL2"


# --- Contrat AG-UI (ce que voit le frontend) ---------------------------------


async def collect(agent: LangGraphAgent, run_input: RunAgentInput) -> list:
    return [event async for event in agent.clone().run(run_input)]


def run_input(thread_id: str, *, messages: list | None = None, resume: list | None = None) -> RunAgentInput:
    return RunAgentInput(
        thread_id=thread_id,
        run_id=str(uuid.uuid4()),
        state={},
        messages=messages or [],
        tools=[],
        context=[],
        forwarded_props={},
        resume=resume,
    )


@pytest.mark.anyio
async def test_agui_interrupt_outcome_and_resume():
    graph = build_graph(
        scripted(
            tool_call("book_flight", {"flight_id": "FL1234", "passenger_name": "Jean Dupont"}, "call_1"),
            AIMessage(content="Réservation confirmée."),
        )
    )
    agent = LangGraphAgent(name="travel", graph=graph, **AGUI_AGENT_OPTIONS)
    thread_id = str(uuid.uuid4())
    user_message = UserMessage(id=str(uuid.uuid4()), role="user", content="Réserve FL1234 pour Jean Dupont")

    events = await collect(agent, run_input(thread_id, messages=[user_message]))

    assert not any(e.type == EventType.RAW for e in events)
    assert not any(e.type == EventType.CUSTOM and e.name == "on_interrupt" for e in events)
    finished = events[-1]
    assert finished.type == EventType.RUN_FINISHED
    assert finished.outcome.type == "interrupt"
    (interrupt,) = finished.outcome.interrupts
    raw = interrupt.metadata["langgraph"]["raw"]
    assert raw["action_requests"][0]["name"] == "book_flight"

    edited = {"flight_id": "FL1234", "passenger_name": "Marie Curie"}
    events = await collect(
        agent,
        run_input(
            thread_id,
            messages=[user_message],
            resume=[
                {
                    "interruptId": interrupt.id,
                    "status": "resolved",
                    "payload": {"decisions": [{"type": "edit", "edited_action": {"name": "book_flight", "args": edited}}]},
                }
            ],
        ),
    )

    finished = events[-1]
    assert finished.type == EventType.RUN_FINISHED
    assert finished.outcome is None or finished.outcome.type == "success"
    results = [e for e in events if e.type == EventType.TOOL_CALL_RESULT]
    assert results and "Marie Curie" in results[0].content


# --- Vrai Claude (optionnel) --------------------------------------------------


def _has_credentials() -> bool:
    from dotenv import load_dotenv

    load_dotenv()
    return bool(os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN"))


@pytest.mark.live
@pytest.mark.skipif(not _has_credentials(), reason="ANTHROPIC_API_KEY non défini")
def test_live_claude_pauses_before_booking():
    graph = build_graph()
    cfg = config()
    result = graph.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": "Réserve directement le vol FL4321 pour le passager Jean Dupont, sans rien me demander d'autre.",
                }
            ]
        },
        cfg,
    )
    (pending,) = result["__interrupt__"]
    assert pending.value["action_requests"][0]["name"] == "book_flight"
