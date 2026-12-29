# ScreenIQ

ScreenIQ is an AI assisted candidate screening workspace. Recruiters turn a hiring brief into a reviewed set of questions, share a published screening link, and inspect candidate responses alongside rule based checks and qualitative observations.

It helps standardize early screening while keeping the recruiter responsible for the hiring decision. The current implementation is suited to technical demonstrations using fictional data; recruiter accounts and production data management are not implemented.

## Contents

- [Architecture](#architecture)
- [Workflow](#workflow)
- [Features](#features)
- [Technology stack](#technology-stack)
- [Project structure](#project-structure)
- [Local setup](#local-setup)
- [Environment variables](#environment-variables)
- [API reference](#api-reference)
- [Deployment](#deployment)
- [Testing](#testing)
- [Screenshots and demo](#screenshots-and-demo)
- [Current limitations](#current-limitations)

## Architecture

The React application calls a FastAPI REST API. The API owns screening validation, question ordering, answer collection and reporting. SQLAlchemy persists projects, questions, applications, answers and reports in PostgreSQL when configured for Supabase, or SQLite by default locally.

```mermaid
flowchart LR
    R[Recruiter] --> UI[React workspace]
    C[Candidate] --> CP[Candidate screening page]
    UI -->|JSON over HTTP| API[FastAPI]
    CP -->|JSON over HTTP| API
    API --> S[Screening services and rules]
    S --> ORM[SQLAlchemy]
    ORM --> DB[(PostgreSQL or SQLite)]
    API --> AI[AI drafting and evaluation]
    AI --> G[Groq]
    AI -.->|Eligible fallback| M[Gemini]
```

Groq is the primary live model provider. Gemini is a fallback for supported transient provider failures and certain Groq JSON validation failures. Model responses are validated against Pydantic contracts. Development mode uses local examples and scaffolding; it does not provide reliable semantic assessment of arbitrary answers.

The hosted layout places the frontend on Vercel, the API on Render and PostgreSQL on Supabase. The browser communicates directly with the configured API origin. An optional combined build serves the frontend from FastAPI.

## Workflow

```mermaid
flowchart TD
    A[Enter hiring brief] --> B[Analyze and review requirements]
    B --> C[Generate or edit questions]
    C --> D[Preview and publish]
    D --> E[Share candidate link]
    E --> F[Candidate submits answers in order]
    F --> G[Apply completion and eligibility rules]
    G --> H[Recruiter reviews report]
    H --> I[Evaluate open responses]
    I --> J[Review evidence and outcome]
```

### Recruiter

1. Select **New screening**, enter a brief and analyze it. The draft contains extracted requirements, preferences, possible ambiguities and excluded criteria.
2. Review the extracted fields. Configure applicable rules and record a resolution for ambiguities. Job specific criteria include a supporting excerpt; automatic checks for confirmation or minimum years require recruiter approval.
3. Generate questions or edit them manually. The editor supports typed answers, grouped fields, screening signals and conditional follow ups. Generation can retain existing questions and fill remaining slots. Preview the candidate experience before publishing.
4. Publish the reviewed flow. Publishing validates question coverage and supporting excerpts, then prevents further editing of the published flow.
5. Copy the candidate link. Open **Candidates** to inspect responses, completion, rule checks and temporary response activity. Select **Evaluate responses** to request qualitative interpretation where applicable.
6. Review the report and its evidence. The application produces screening outcomes for review; the recruiter makes the hiring decision.

### Candidate

1. Open the published link and enter a name to begin.
2. Answer the current question. Answers are saved as the candidate continues. Conditional follow ups appear when their earlier answer matches the configured condition.
3. Resume using the application ID or the browser's saved reference. A failed save response triggers a check for an already saved answer.
4. Complete the flow or choose to finish early. The report records the completion calculation and any applicable checks.

## Features

| Feature | How it works |
|---|---|
| Brief analysis | Extracts structured requirements using the configured provider. Recruiters can edit them, resolve ambiguities and review excluded criteria. |
| Question drafting | Generates a requested number of questions, validates counts and duplicate prompts, and uses a separate model review for relevance. The backend checks signal coverage and can add or group missing rule questions. |
| Question editor | Supports yes/no, multiple choice, numeric, short text, long text and grouped answers. Questions can be reordered and conditional follow ups refer to earlier simple questions. |
| Draft recovery and preview | The editor keeps unsaved changes in browser session storage for recovery. Recruiters can preview the candidate flow without saving preview answers. |
| Sharing and navigation | Published projects expose a candidate link. The workspace lists projects and supports candidate search and filtering. Repeated project titles are grouped in the candidate filter. |
| Rule checks | Explicit answers are mapped to configured signals. Checks cover experience, a legacy banking exception, shifts, weekends, language, salary and job specific criteria. Missing or unapproved information can require review. |
| Completion policy | Counts answered applicable questions, including explicit false and zero values. A grouped question counts when all its fields are answered. Below the configured percentage, the report records a failed completion check. |
| Qualitative evaluation | On recruiter request, the model interprets open ended answers against their questions. It classifies relevance, records uncertainty and supplies quotes that the backend checks against the original answers. Relevance can affect the outcome or require review. |
| Response activity | The candidate form records paste counts, largest pasted length and timing. The backend summarizes indicators such as repeated paste events or fast responses. Clipboard content is not stored. Indicators do not change the screening outcome. |
| Candidate reports | Shows original responses, eligibility checks, completion, qualitative findings and available activity indicators. Reports can be rechecked for completion. |
| Demo lab | Creates a fictional Larkfield screening and three scripted applications through the screening pipeline. Demo candidates appear separately from other candidates. The demo uses labelled development evaluation. |

The response activity summary lives in process memory for up to two hours of inactivity and is subject to eviction. It can disappear on restart or when requests reach another process. A paste or short response time is an observation, not proof of misconduct.

### Outcomes

| Outcome | Meaning |
|---|---|
| `meets` | Applicable checks pass and no review or missing check remains. |
| `does_not_meet` | At least one check fails, including a failed completion or relevance check. |
| `needs_review` | A check requires review, qualitative evaluation is pending or uncertain, or no checks are configured. |
| `insufficient_information` | Required information is missing and no failed check takes precedence. |

Open answer relevance is scored from model classifications: relevant 100, partially relevant 50, irrelevant 0 and uncertain 50. The average is used for the relevance check; uncertain classifications require review. These are screening outputs, not hiring decisions.

## Technology stack

| Layer | Technologies | Role |
|---|---|---|
| Browser | React 18, TypeScript, Vite | Recruiter workspace and candidate pages |
| Presentation | Tailwind CSS, PostCSS, Lucide React | Styling and interface icons |
| API | Python, FastAPI, Uvicorn | REST routes and application runtime |
| Contracts | Pydantic, pydantic-settings | Request validation, model schemas and configuration |
| Persistence | SQLAlchemy, PostgreSQL, SQLite | Relational storage; Supabase hosts PostgreSQL in the hosted layout |
| AI | Groq, Gemini, HTTPX | Model requests and fallback using structured JSON |
| Verification | pytest, FastAPI TestClient, Node test runner | Backend tests and frontend rendering test |
| Hosting | Vercel, Render, Supabase | Frontend, API and hosted database respectively |
| Local packaging | Docker, Docker Compose | Optional combined application with a SQLite volume |

## Project structure

```text
ScreenIQ/
├── frontend/
│   ├── src/
│   │   ├── pages/          # Workspace, editor, candidates and screening pages
│   │   ├── components/     # Forms, preview, reports and shared UI
│   │   ├── services/       # API client
│   │   └── types/          # TypeScript contracts
│   ├── tests/              # Frontend rendering test
│   ├── package.json        # Scripts and dependencies
│   └── vercel.json         # Build and candidate route configuration
├── backend/
│   ├── app/
│   │   ├── api/            # HTTP routes
│   │   ├── ai/             # Provider adapters, prompts and contracts
│   │   ├── core/           # Settings and database setup
│   │   ├── models/         # SQLAlchemy models
│   │   ├── schemas/        # Pydantic contracts
│   │   ├── rules/          # Eligibility, completion and activity calculations
│   │   ├── services/       # Screening, evaluation and demo workflows
│   │   ├── main.py         # FastAPI application
│   │   └── web.py          # Optional frontend hosting
│   ├── scripts/            # Optional live demonstration script
│   ├── tests/              # Backend test suite
│   └── requirements.txt    # Python dependencies
├── docs/                   # Design, deployment and historical test notes
├── .env.example            # Configuration template
├── render.yaml             # Render Blueprint
├── Dockerfile              # Combined image
└── compose.yaml            # Local container setup
```

## Local setup

Use Python 3.12, Node.js 20 or newer and npm. Run commands from the repository root unless a step specifies otherwise.

### 1. Clone and configure

```powershell
git clone https://github.com/abhinav24x/ScreenIQ.git
Set-Location ScreenIQ
Copy-Item .env.example .env
```

Edit the root `.env` file. Set `SCREENIQ_AI_MODE=development` for an offline walkthrough. For live drafting and evaluation, use `SCREENIQ_AI_MODE=groq` and configure `GROQ_API_KEY`. Add `GEMINI_API_KEY` if you want fallback. The default database is local SQLite; no hosted database is needed for local development.

### 2. Start the API

From the repository root:

```powershell
Set-Location backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

On macOS or Linux, create the virtual environment with `python3 -m venv .venv` and use `.venv/bin/python` in place of the Windows interpreter path.

### 3. Start the frontend

In a second terminal, from the repository root:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). FastAPI serves its interactive API reference at [http://localhost:8000/docs](http://localhost:8000/docs). The default development API address is `http://localhost:8000`.

### Optional: hosted database

Set `SCREENIQ_DATABASE_URL` to a SQLAlchemy compatible PostgreSQL connection URL for your Supabase project. The API creates missing tables at startup. Local SQLite data is not transferred automatically. See [Supabase connection documentation](https://supabase.com/docs/guides/database/connecting-to-postgres).

### Optional: combined local build

From `frontend`, build with `VITE_API_BASE_URL` set to `/`. Then set `SCREENIQ_WEB_DIST` to the built `frontend/dist` directory and start the API from `backend`. Alternatively, with Docker Compose installed and a root `.env` file:

```powershell
docker compose up --build
```

Open [http://localhost:8000](http://localhost:8000). Stop with Ctrl+C and use `docker compose down` to remove the container. The named volume retains the local SQLite database.

## Environment variables

Backend settings are loaded from the root `.env` or the process environment. Frontend Vite variables are read at build time. Never put provider keys or database credentials in `VITE_` variables.

| Variable | Default / purpose |
|---|---|
| `SCREENIQ_APP_NAME` | `ScreenIQ`; API service name. |
| `SCREENIQ_FRONTEND_ORIGIN` | `http://localhost:5173`; frontend origin accepted by the API. |
| `SCREENIQ_DATABASE_URL` | `sqlite:///./screeniq.db`; SQLAlchemy database URL, relative to the API working directory for SQLite. |
| `SCREENIQ_AI_MODE` | `groq` or `development`; selects live provider use or offline examples. |
| `GROQ_API_KEY` | Backend credential for Groq; required for live Groq requests. |
| `GEMINI_API_KEY` | Backend credential for Gemini fallback. |
| `SCREENIQ_GROQ_MODEL` | `openai/gpt-oss-20b`; Groq model identifier. |
| `SCREENIQ_GEMINI_MODEL` | `gemini-3.5-flash-lite`; Gemini model identifier. |
| `SCREENIQ_QUESTION_SAFETY_MAX` | 20; runtime generation ceiling, from 5 to 50. |
| `SCREENIQ_MIN_COMPLETION_PERCENT` | 60; minimum answered percentage, from 1 to 100. |
| `SCREENIQ_INTEGRITY_FAST_SECONDS` | 5; threshold for a fast response indicator. |
| `SCREENIQ_INTEGRITY_LARGE_PASTE_CHARACTERS` | 300; threshold for a large paste indicator. |
| `SCREENIQ_WEB_DIST` | Unset; optional path to a built frontend for FastAPI to serve. |
| `VITE_API_BASE_URL` | Development defaults to `http://localhost:8000`; production defaults to the browser origin. Set to the API origin for separate hosting. |

Render's Blueprint also specifies `PYTHON_VERSION` for its build runtime. The Render start command uses the platform supplied `PORT`.

## API reference

All routes below are relative to `/api`. Interactive request and response schemas are available at `/docs`. IDs are returned by the API; request bodies and responses use JSON.

| Method and route | Input | Response / purpose |
|---|---|---|
| `GET /health` | None | Service name and health status. |
| `GET /ai/status` | None | AI mode, model configuration and question ceiling. |
| `POST /briefs/analyze` | `{ "brief": "..." }` | 201; provider metadata and a new draft job. |
| `POST /jobs` | Title, optional company, location, brief and requirements | 201; manually created job. |
| `GET /jobs` | None | List of jobs including questions. |
| `GET /jobs/{job_id}` | Job ID | Job details and ordered questions. |
| `PUT /jobs/{job_id}` | Job fields and requirements | Updated draft job. |
| `POST /jobs/{job_id}/analyze` | Job ID | Replaces draft requirements and clears its questions; returns provider metadata and job. |
| `POST /jobs/{job_id}/generate-questions` | Optional `{ "questions": [...] }` | Provider metadata and draft with generated questions. |
| `PUT /jobs/{job_id}/questions` | `{ "questions": [...] }` | Updated draft with validated ordered questions. |
| `GET /jobs/{job_id}/question-validation` | Job ID | Coverage readiness and missing rules. |
| `POST /jobs/{job_id}/publish` | Job ID | Published job after validation. |
| `GET /screenings/{job_id}` | Published job ID | Public screening details and question count. |
| `POST /screenings/{job_id}` | `{ "name": "..." }` | 201; application session and next question. |
| `GET /applications/{candidate_id}` | Application ID | Current session and saved messages. |
| `POST /applications/{candidate_id}/answers` | `question_id`, `value` and optional `activity` | Updated session; validates the current answer. |
| `POST /applications/{candidate_id}/finish` | Application ID | Completed session and report creation. |
| `GET /jobs/{job_id}/candidates` | Job ID | Candidate summaries and available reports. |
| `GET /candidates/{candidate_id}` | Candidate ID | Candidate summary and report. |
| `POST /candidates/{candidate_id}/evaluate` | Candidate ID | Updated summary after qualitative evaluation. |
| `POST /candidates/{candidate_id}/check-completion` | Candidate ID | Updated report after recalculating completion. |
| `POST /demos/larkfield` | None | 201; fictional job ID and three candidate outcomes. |

Draft operations reject published jobs. Invalid inputs or missing rule coverage can return 422; unavailable records return 404. Provider failures can return 502 or 503.

## Deployment

| Service | Responsibility | Repository configuration |
|---|---|---|
| Vercel | Builds and serves the React frontend | `frontend/vercel.json`; root directory `frontend` |
| Render | Runs FastAPI and connects to the database and AI providers | `render.yaml`; root directory `backend` |
| Supabase | Hosts PostgreSQL tables | Connection supplied to Render through `SCREENIQ_DATABASE_URL` |

1. Create a Supabase project and obtain its PostgreSQL connection URL.
2. Create the Render web service from `render.yaml` or configure the equivalent build and start commands. Set the database URL, Groq key, optional Gemini key and frontend origin in the service environment.
3. Import the frontend into Vercel with root directory `frontend`. Set `VITE_API_BASE_URL` to the Render service origin and build.
4. Set `SCREENIQ_FRONTEND_ORIGIN` to the deployed Vercel origin. Check `/api/health` and open a fictional screening from the frontend.

The Render Blueprint builds with `pip install -r requirements.txt` and starts with `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Vercel runs `npm run build` and serves `dist`. Connected Git deployments can rebuild when changes are pushed to the configured branch. Hosting settings and current deployment status must be checked in the respective service dashboards.

## Testing

From `backend` with the virtual environment active:

```powershell
python -m pytest -q
```

The suite covers health, brief extraction, provider fallback, question validation and relevance, publishing, branching, candidate sessions, eligibility rules, completion, qualitative evaluation, response activity, demo flows and combined hosting. Provider calls in automated tests use controlled responses.

From `frontend`:

```powershell
npm run build
node --test tests/integrity.test.mjs
```

The build runs TypeScript and Vite. The Node test renders the response activity panel with available and unavailable data.

An optional live script uses a temporary SQLite database and sends fictional data to the configured provider:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m scripts.verify_live_demo --live
```

This command makes external model requests and may consume provider quota. Historical verification notes are in [docs/test-results.md](docs/test-results.md).

## Screenshots and demo

Add project assets here when available:

- **Recruiter overview:** [Screenshot placeholder]
- **Requirements and question editor:** [Screenshot placeholder]
- **Candidate screening:** [Screenshot placeholder]
- **Candidate report:** [Screenshot placeholder]
- **Hosted demo:** [Demo link placeholder]

For a local demonstration, open **Demo lab** and run the fictional Larkfield scenario. The three profiles illustrate a passing case, a failed availability check and a case requiring review.

## Current limitations

- The recruiter workspace does not implement user accounts or role based access. Use fictional data for demonstrations.
- Candidate activity indicators are temporary and are not persisted with reports.
- Startup creates missing tables and contains limited compatibility adjustments. A managed migration process and production retention policy are not implemented.
- AI output can be incomplete or incorrect. Exact quote matching verifies that evidence appears in the answer; it does not establish the correctness of the interpretation.
- Provider processing can include candidate questions and answers when a recruiter initiates evaluation. Review the processing notice and use appropriately authorized data.
