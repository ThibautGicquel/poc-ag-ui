# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

POC: a Claude-powered travel agent (LangGraph) whose human-in-the-loop (HITL) pauses are carried over the AG-UI protocol to a small React UI. Mock tools only (no real booking APIs). The user communicates in French; UI strings, prompts and docs are in French.

## Commands

Backend (`backend/`, Python ≥3.13, managed with uv; not a package, run from `backend/`):
- `uv sync` — install
- `uv run uvicorn app.main:app --reload --port 8000` — serve AG-UI endpoint at `POST /agent` (health: `GET /agent/health`)
- `uv run pytest` — all tests; the `live` test (real Claude call) is skipped without `ANTHROPIC_API_KEY`
- `uv run pytest tests/test_agent_hitl.py::test_agui_interrupt_outcome_and_resume` — single test
- `uv run pytest -m live` — only the real-API test

Frontend (`frontend/`, Vite + React 19 + TS):
- `npm install`, `npm run dev` (port 5173), `npm run typecheck`, `npm run build`
- `VITE_AGENT_URL` overrides the backend URL (default `http://localhost:8000/agent`)

## Architecture

- `backend/app/agent.py` — `build_graph(model=None, checkpointer=None)` → `langchain.agents.create_agent` with `ChatAnthropic` (`claude-opus-5-5`), the tools, `HumanInTheLoopMiddleware(interrupt_on=INTERRUPT_ON)` and `InMemorySaver` (state lost on restart). Also defines `AGUI_AGENT_OPTIONS`, shared by the server and tests.
- `backend/app/tools.py` — deterministic mock tools. `book_flight`/`book_hotel` are gated by the middleware; `ask_user` calls `langgraph.types.interrupt()` itself.
- `backend/app/main.py` — FastAPI + CORS, wraps the graph in `ag_ui_langgraph.LangGraphAgent` and mounts it with `add_langgraph_fastapi_endpoint`.
- `frontend/src/useTravelAgent.ts` — owns one `HttpAgent` per conversation (its `threadId` = LangGraph checkpoint thread). `HttpAgent` applies stream events to `agent.messages` itself; the hook mirrors them via `onMessagesChanged` and reads interrupts from `onRunFinishedEvent`.
- `frontend/src/hitl.ts` — TypeScript mirror of the HITL payload contract; `components/hitl/InterruptRenderer.tsx` dispatches to `ApprovalCard` / `ChoiceCard`.

### HITL ↔ AG-UI contract (change both sides together)

1. Interrupt: the run ends with `RUN_FINISHED.outcome = {type: "interrupt", interrupts: [...]}`. The raw value passed to `interrupt()` is at `interrupts[i].metadata.langgraph.raw`. The legacy `CUSTOM on_interrupt` event is disabled.
2. Raw value shapes:
   - Middleware: `{action_requests: [{name, args, description}], review_configs: [{action_name, allowed_decisions}]}`
   - `ask_user`: `{type: "choice", question, options, allow_free_text}`
3. Resume: a new run on the same `threadId` with `RunAgentInput.resume = [{interruptId, status: "resolved", payload}]`. A single resolved entry becomes `Command(resume=payload)`.
   - Middleware payload: `{decisions: [{type: "approve"} | {type: "edit", edited_action: {name, args}} | {type: "reject", message?}]}`, one decision per action, in order.
   - `ask_user` payload: `{answer: string}`
   - `status: "cancelled"` arrives as `{"__agui_cancelled__": True, ...}`. `ask_user` handles it; the middleware does not, so the UI sends `reject` instead.
4. After an `edit`, the middleware prefixes the tool result with "Note: a human reviewer replaced this tool call…". Tests rely on this.

## Gotchas

- Keep `emit_raw_events=False`: RAW events forward LangChain internals, and on a model error they include the HTTP request headers, i.e. the API key, to the browser.
- Claude Opus 5.5: thinking cannot be disabled (adaptive, `display: "summarized"`, `effort` controls depth); forced `tool_choice` (`any`/`tool`) returns 400; server-side refusal fallback is enabled via `betas=["server-side-fallback-2026-07-01"]` + `model_kwargs={"fallbacks": "default"}`. Don't rewrite past messages in graph state (thinking blocks must be replayed unchanged).
- Tests use `ScriptedChatModel` (in `tests/test_agent_hitl.py`), which overrides `_stream` because `GenericFakeChatModel` drops `tool_calls` when streaming, and ag-ui-langgraph always streams.
