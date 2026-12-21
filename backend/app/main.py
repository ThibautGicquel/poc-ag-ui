"""Serveur FastAPI qui expose l'agent LangGraph via le protocole AG-UI (SSE)."""

import os

from ag_ui_langgraph import LangGraphAgent, add_langgraph_fastapi_endpoint
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

from .agent import AGUI_AGENT_OPTIONS, build_graph  # noqa: E402  (après load_dotenv)

app = FastAPI(title="POC AG-UI — agent voyage")

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("FRONTEND_ORIGINS", "http://localhost:5173").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)

agent = LangGraphAgent(
    name="travel",
    description="Assistant de voyage avec validation humaine des réservations",
    graph=build_graph(),
    **AGUI_AGENT_OPTIONS,
)

add_langgraph_fastapi_endpoint(app, agent, "/agent")
