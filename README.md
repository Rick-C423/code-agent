# AI Repository Copilot

AI Repository Copilot is a run-ready Python backend for analyzing GitHub or local code repositories. It can clone or load a repository, scan the project tree, detect the technology stack, search code, answer repository questions through a LangGraph workflow, and generate Markdown analysis reports.

The recommended local workflow is Windows + Miniconda + the project-local `.venv` conda environment.

## Features

- Web demo page at `http://127.0.0.1:8000/`
- FastAPI endpoints for repository analysis, chat, tree lookup, and report generation
- Repository clone/load with safe scanning and file size limits
- Rule-based technology stack detection for Python, Java, Node, Docker, databases, and middleware
- Project structure diagram with directory tree and module graph views
- File/class/method value map with static AST-based explanations
- Persisted local analysis workflow artifacts under `data/artifacts/{repo_id}`
- Runtime configuration editor in the Web UI
- Workflow job monitor and LLM conversation trace viewer
- Code search by keyword, file name, class/function name, and config keys
- FAISS-backed RAG retrieval with OpenAI-compatible embeddings
- LangGraph agent workflow with planner, router, tools, reflection, and answer nodes
- FastMCP server exposing repository analysis tools

## Quick Start

Run these commands from the project root in PowerShell:

```powershell
.\scripts\setup.ps1
.\scripts\build-frontend.ps1
.\scripts\start.ps1
```

Then open:

- Web demo: `http://127.0.0.1:8000/`
- API docs: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`

Run tests:

```powershell
.\scripts\test.ps1
```

## Frontend

The Web UI is built with Vue 3, TypeScript, Vite, Pinia, Vue Router, and Element Plus. It is still served by FastAPI from `app/static`, so local production usage is not a separate frontend/backend deployment.

Build the Vue UI into the backend static directory:

```powershell
.\scripts\build-frontend.ps1
```

Develop the frontend with Vite hot reload:

```powershell
cd frontend
npm install
npm run dev
```

The legacy static UI is kept under `app/static/legacy/` as a rollback copy.

Run the local demo flow against a running API:

```powershell
.\scripts\demo.ps1
```

## Configuration

`setup.ps1` creates `.env` from `.env.example` when `.env` does not exist.

You can edit runtime configuration from the Web UI:

1. Open `http://127.0.0.1:8000/`
2. Switch to the `Config` tab
3. Pick a provider preset or fill custom OpenAI-compatible settings
4. Click `Save`, `Validate`, or `Save & Validate`

The UI calls `/config`, writes `.env`, refreshes backend settings without a manual restart, and can call `/config/validate` to test the chat and embedding providers.

## Runtime Status And LLM Traces

The Web UI includes a `Monitor` tab:

- Current workflow job status
- Per-node workflow progress and duration
- LLM request messages
- LLM responses
- LLM validation errors or chat errors

Useful endpoints:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/repo/analyze-workflow/jobs -ContentType "application/json" -Body $body
Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/repo/analyze-workflow/jobs/<job_id>
Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/traces/llm
```

```env
LLM_API_KEY=
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini

EMBEDDING_API_KEY=
EMBEDDING_BASE_URL=https://api.openai.com/v1
EMBEDDING_MODEL=text-embedding-3-small

REPO_BASE_DIR=data/repos
VECTOR_BASE_DIR=data/indexes
REPORT_BASE_DIR=data/reports
DATABASE_URL=sqlite:///data/app.db
MAX_FILE_SIZE_BYTES=1048576
```

OpenAI-compatible providers can be used by changing `LLM_BASE_URL`, `LLM_MODEL`, `EMBEDDING_BASE_URL`, and `EMBEDDING_MODEL`.

Examples:

```env
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_MODEL=deepseek-chat
```

```env
LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_MODEL=qwen-plus
```

Without `LLM_API_KEY`, chat uses deterministic local evidence. Without `EMBEDDING_API_KEY`, scanning, search, tech detection, and reports still work; RAG returns a clear configuration error.

## API Examples

Analyze a local repository:

```powershell
$body = @{ local_path = "C:\code\PythonProject\code-agent" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/repo/analyze -ContentType "application/json" -Body $body
```

Run the full persisted analysis workflow:

```powershell
$body = @{ local_path = "C:\code\PythonProject\code-agent" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/repo/analyze-workflow -ContentType "application/json" -Body $body
```

Workflow outputs are written to:

```text
data/artifacts/<repo_id>/
├── manifest.json
├── repo_tree.json
├── tech_stack.json
├── code_map.json
├── symbols.json
├── vector_index.json
├── file_summaries/
└── workflow_runs/
```

Analyze a GitHub repository:

```powershell
$body = @{ repo_url = "https://github.com/tiangolo/fastapi" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/repo/analyze -ContentType "application/json" -Body $body
```

Ask a question:

```powershell
$body = @{ repo_id = "<repo_id>"; question = "这个项目怎么启动？" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/chat -ContentType "application/json" -Body $body
```

Generate a report:

```powershell
$body = @{ repo_id = "<repo_id>" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/report/generate -ContentType "application/json" -Body $body
```

Load the code value map:

```powershell
Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/repo/<repo_id>/code-map
```

Load the project structure diagram data:

```powershell
Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/repo/<repo_id>/structure
```

Load the artifact manifest:

```powershell
Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/repo/<repo_id>/artifacts
```

Get symbol index:

```powershell
Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/repo/<repo_id>/symbols
```

Get one file summary:

```powershell
Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/repo/<repo_id>/files/app/main.py/summary
```

## MCP Server

```powershell
.\.venv\python.exe -m app.mcp.server
```

## Docker

Docker is optional for this MVP.

```powershell
copy .env.example .env
docker compose up --build
```

## Troubleshooting

- `conda was not found`: install Miniconda or add conda to PATH.
- `.venv was not found`: run `.\scripts\setup.ps1`.
- Port `8000` is busy: run `.\scripts\start.ps1 -Port 8010`.
- RAG is unavailable: set `EMBEDDING_API_KEY` and compatible embedding settings in `.env`.
- LLM answers are deterministic: set `LLM_API_KEY` and compatible chat model settings in `.env`.
- File/class/method explanations work without LLM. They are generated from AST, naming rules, folder roles, imports, and decorators.
