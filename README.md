# ScreenIQ

ScreenIQ turns hiring briefs into recruiter-reviewed screening flows. It combines Groq-assisted drafting and qualitative interpretation with deterministic Python eligibility checks. Recruiters retain final hiring authority.

## Features

- Extract and edit structured requirements, ambiguities and excluded criteria.
- Generate, edit, reorder, preview and publish a configurable number of screening questions per project.
- Share candidate links, collect answers one at a time and resume saved applications.
- Review rule outcomes, original answers and evidence-based qualitative observations.
- Run three fictional Larkfield scenarios through the actual screening pipeline, in a separate demo-candidate view.
- Group identical project titles into one candidate filter option, including repeated runs of the same screening type.

## Architecture

```text
React / Vite / TypeScript / Tailwind
     Vercel   | REST
          FastAPI on Render
             |-- SQLAlchemy / Supabase PostgreSQL (hosted)
             |-- SQLite (local)
             |-- Python eligibility rules
             `-- Groq primary / Gemini fallback
```

`frontend/src/` contains pages, components, types and API clients. `backend/app/api/` exposes REST routes. `models/`, `schemas/`, `services/`, `rules/` and `ai/` separate persistence, contracts, workflows, rules and prompts. `backend/tests/` contains automated tests. `docs/` records decisions, AI usage and test results.

## Windows development setup

Install Python 3.12 and Node.js 20 or newer with npm. Run the following from the project root in PowerShell. The environment file is copied only if it does not already exist.

```powershell
Set-Location D:\ScreenIQ
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
Set-Location backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

In a second PowerShell terminal

```powershell
Set-Location D:\ScreenIQ\frontend
npm ci
npm run dev
```

Open [ScreenIQ](http://localhost:5173). The API documentation is at [localhost:8000/docs](http://localhost:8000/docs).

## Configuration

Set `GROQ_API_KEY` in the root `.env` for live Groq calls. Keep that file local. `SCREENIQ_AI_MODE=groq` is the default. Set `SCREENIQ_AI_MODE=development` for offline examples and restart the backend. Development mode uses deterministic examples and generic scaffolding for unfamiliar briefs. Review and complete that scaffolding manually.

Groq is the primary live provider. Set the backend-only `GEMINI_API_KEY` to enable automatic Gemini fallback for brief extraction, question generation and relevance review, and recruiter-initiated qualitative evaluation. Fallback occurs after Groq HTTP 429, or after one retry for HTTP 5xx and connection/timeout failures. Other non-transient HTTP errors and invalid structured responses do not trigger fallback. Configure `GEMINI_API_KEY` in Render under the `screeniq-api` service environment settings. Never set it in Vercel or a `VITE_` variable. Gemini defaults to `gemini-3.5-flash-lite`, configurable with `SCREENIQ_GEMINI_MODEL`. If the Gemini key is absent, Groq still runs normally and a fallback attempt returns a configuration error.

`SCREENIQ_GROQ_MODEL` defaults to `openai/gpt-oss-20b`. `SCREENIQ_DATABASE_URL` defaults to `sqlite:///./screeniq.db`, relative to the backend working directory. `VITE_API_BASE_URL` controls the development API address. `SCREENIQ_FRONTEND_ORIGIN` sets the development frontend origin. `SCREENIQ_WEB_DIST` optionally points to a built frontend directory for combined hosting.

New screening projects default to five questions. Recruiters can change the count per project. Set
`SCREENIQ_QUESTION_SAFETY_MAX` to configure the system-wide generation ceiling. It defaults to 20
and accepts values from 5 through 50. Restart the backend after changing it. Lowering the ceiling
does not rewrite saved projects, but generation and edits above the new ceiling are rejected until
the count is reduced or the ceiling is raised.

Screenings require at least `SCREENIQ_MIN_COMPLETION_PERCENT` percent of applicable questions
to have responses. The default is 60, and valid values are 1–100. Blank, whitespace-only and null
answers count as unanswered. Explicit text such as “I don't know”, “N/A” and “Nil” counts as a
response. A grouped question counts as answered when every field has a response. Below the
threshold, the report records a failed completion check for recruiter review. Existing reports
are unchanged until a recruiter selects **Recheck completion**.

## Hosted deployment

The hosted layout uses Vercel for the frontend, Render for FastAPI and Supabase PostgreSQL for persistent storage. Local development continues to use SQLite by default. Existing local records are not automatically copied to Supabase.

1. Create a Supabase project and obtain its PostgreSQL connection string. Use a SQLAlchemy-compatible `postgresql://` URL for `SCREENIQ_DATABASE_URL` in Render. For an IPv4-only host, the Supabase session pooler is an option. Follow the [connection guide](https://supabase.com/docs/guides/database/connecting-to-postgres).
2. In Render, import the repository using the `render.yaml` Blueprint, or create a Python web service with root directory `backend`. Set `SCREENIQ_DATABASE_URL` to the database URL, `GROQ_API_KEY` to your Groq key and `SCREENIQ_FRONTEND_ORIGIN` to the Vercel origin. The build and start commands are in `render.yaml`. The app creates missing tables on startup.
3. In Vercel, import the repository with root directory `frontend`. Set `VITE_API_BASE_URL` to the Render service URL before building. The included `vercel.json` configures the build and candidate link routing. Redeploy after changing the frontend variable.
4. Update the Render frontend origin to the final Vercel URL, then check `/api/health` and run the fictional demo from the frontend. Render free services may sleep after inactivity.

The hosted application is for fictional assessment demonstrations. The current recruiter API lacks account controls, and the project does not include managed schema migrations or a production data retention process. Do not enter real candidate data or use it for live hiring.

Platform references are available in [deployment notes](docs/deployment.md).

Recognizable numeric salary ceilings are handled locally and numeric amounts are withheld from drafting requests. Redaction is best-effort. Use fictional or appropriately authorized briefs. Qualitative evaluation sends open-ended questions and answers to the configured AI service only when the recruiter initiates and confirms it. Groq is primary; a transient failure may send the same data to Gemini fallback. Responses may contain personal information.

## Recruiter walkthrough

1. Select **New screening**, enter a brief and analyze it.
2. Review mandatory and preferred requirements, warnings and proposed interpretations. Record the recruiter decision and configure the corresponding rules.
3. Generate and edit questions, preview them, save and publish.
4. Select **Share link**. Candidates can answer, resume after refreshing or use their application ID to resume manually.
5. Open **Candidates**, inspect the report and select **Evaluate responses**. Review quoted evidence and uncertainty alongside the mandatory checks. The recruiter retains final authority.

Local candidate links work on the same computer. Other devices need reachable frontend and API addresses. Configure `VITE_API_BASE_URL` and `SCREENIQ_FRONTEND_ORIGIN` for the development addresses in use.

## Demonstration lab

Open **Demo lab** and select **Run fictional demo**. Each run creates a published Larkfield project and three fictional applications using the shared screening pipeline. Qualitative evaluation is labelled development mode and makes no Groq calls.

Demo applications appear under **Demo candidates** in the sidebar. The regular **Candidates** page contains other applications only. Repeated demo runs stay in the demo page, and the project filter groups repeated projects with the same title into one screening type.

| Candidate | Expected result |
|---|---|
| A | Meets mandatory requirements |
| B | Does not meet the weekend requirement |
| C | Banking exception passes, salary needs review |

Select **Open example brief** to analyze an unrelated Data Analyst role or replace it with your own brief.

## Verification

```powershell
Set-Location D:\ScreenIQ\backend
.\.venv\Scripts\python.exe -m pytest -q
Set-Location D:\ScreenIQ\frontend
npm run build
```

An optional live check sends a fictional Data Analyst brief and synthetic answers to Groq. It uses a temporary database.

```powershell
Set-Location D:\ScreenIQ\backend
.\.venv\Scripts\python.exe -m scripts.verify_live_demo --live
```

## Combined local build

Build the frontend for same-origin API calls, then serve it from FastAPI.

```powershell
Set-Location D:\ScreenIQ\frontend
$env:VITE_API_BASE_URL = "/"
npm run build
Remove-Item Env:VITE_API_BASE_URL
Set-Location D:\ScreenIQ
$env:SCREENIQ_WEB_DIST = (Resolve-Path .\frontend\dist).Path
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [localhost:8000](http://localhost:8000). Close the terminal or remove `SCREENIQ_WEB_DIST` from the session before returning to the separate development setup.

## Container packaging

With Docker Compose installed and `.env` configured

```powershell
Set-Location D:\ScreenIQ
docker compose up --build
```

Open [localhost:8000](http://localhost:8000). Stop with Ctrl+C, then run `docker compose down` to remove the container. The named volume retains the SQLite database. The container configuration is intended for local demonstrations.

## API overview

Interactive schemas are available at `/docs`.

| Route | Purpose |
|---|---|
| `GET /api/health` | Health check |
| `GET /api/ai/status` | Configured AI mode |
| `POST /api/briefs/analyze` | Create a draft from a brief |
| `PUT /api/jobs/{id}` | Edit draft requirements |
| `POST /api/jobs/{id}/generate-questions` | Generate draft questions |
| `PUT /api/jobs/{id}/questions` | Replace ordered questions |
| `POST /api/jobs/{id}/publish` | Publish the approved flow |
| `GET /api/screenings/{id}` | Published candidate landing details |
| `POST /api/screenings/{id}` | Start an application |
| `GET /api/applications/{id}` | Resume a saved application |
| `POST /api/applications/{id}/answers` | Submit the current answer |
| `GET /api/jobs/{id}/candidates` | List applications |
| `GET /api/candidates/{id}` | Review a report |
| `POST /api/candidates/{id}/evaluate` | Evaluate open-ended responses |
| `POST /api/demos/larkfield` | Run the local fictional demo |

## Limitations

ScreenIQ is a local technical-assessment application. Recruiter identity and access management, production data retention, managed database migrations, monitoring and deployment operations remain future work. Do not expose the current recruiter API publicly or use it for real hiring decisions without the appropriate organizational review. AI observations can be incomplete or mistaken. Exact quote checks establish quotation provenance, and recruiters must assess the interpretation.
# Temporary response integrity indicators

Candidate answer fields record paste counts, the largest pasted text length, and
question timing. Clipboard text is not stored. The recruiter report shows descriptive
indicators separately from assessment outcomes. No additional Groq requests are made.

Integrity data is held only in the backend process memory for up to two hours of
inactivity, subject to eviction. It is lost on restart and may be unavailable when
requests reach a different worker. Historical integrity records are not persisted.
The pending `backend/migrations/001_response_integrity.sql` is not required or executed.

Optional settings `SCREENIQ_INTEGRITY_FAST_SECONDS` and
`SCREENIQ_INTEGRITY_LARGE_PASTE_CHARACTERS` default to 5 seconds and 300 characters.
