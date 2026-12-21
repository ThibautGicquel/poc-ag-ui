# poc-ag-ui

POC d'un agent conversationnel (Claude) avec **human-in-the-loop** côté agent (LangGraph) et rendu des demandes de validation dans une UI web via le protocole **AG-UI**.

Scénario : un assistant voyage qui cherche des vols et des hôtels (données fictives), demande à l'utilisateur de choisir parmi les résultats, puis demande une validation avant chaque réservation. L'utilisateur peut approuver, modifier les arguments ou refuser avec un motif.

```text
frontend/  Vite + React + @ag-ui/client    →  POST /agent (SSE AG-UI)
backend/   FastAPI + ag-ui-langgraph + LangGraph (create_agent + HumanInTheLoopMiddleware) + Claude
```

## Démarrage

Prérequis : [uv](https://docs.astral.sh/uv/) et Node.js 20+.

**Identifiants Claude** : copier `backend/.env.example` en `backend/.env` et renseigner `ANTHROPIC_API_KEY`. Si `ant auth login` est configuré, le SDK Anthropic peut aussi utiliser ce profil sans clé dans `.env`.

```bash
# Terminal 1 : backend sur http://localhost:8000
cd backend
uv sync
uv run uvicorn app.main:app --reload --port 8000

# Terminal 2 : frontend sur http://localhost:5173
cd frontend
npm install
npm run dev
```

Exemple de demande : « Trouve-moi un vol Paris → Lisbonne le 15 mars et un hôtel pour 3 nuits. »

## Tests

```bash
cd backend
uv run pytest            # tests hors-ligne (faux modèle) + test live sauté sans clé
uv run pytest -m live    # uniquement le test qui appelle le vrai Claude

cd frontend
npm run typecheck
```
