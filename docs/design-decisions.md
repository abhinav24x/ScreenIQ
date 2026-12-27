# Design decisions

ScreenIQ targets recruiters who need to turn informal hiring briefs into consistent screening flows. The Larkfield Bank example provides a useful demonstration of conflicting experience requirements and inappropriate age preferences.

The browser and API run independently during development. FastAPI provides typed request and response contracts. SQLAlchemy and SQLite provide local persistence. AI handles extraction and interpretation of language. Deterministic Python rules handle explicit eligibility thresholds and preserve reasons for review.

The planned workflow flags ambiguous requirements for recruiter approval, excludes age from screening and keeps confidential budget information out of candidate views. Human recruiters retain hiring authority. Production deployment and account management are outside Stage 1.

Stage 2 stores structured requirements and ordered questions in SQLite. Publishing freezes a flow so existing applications retain the approved questions. Candidate answers are collected in order, with optional branches referencing earlier answers. Rules use explicit question signals and produce reviewable checks. Unresolved fresher policy and unclear salary responses require review.

Stage 3 uses Groq JSON mode with Pydantic validation and one retry for malformed output. Numeric amounts are withheld locally from extraction requests. Recognizable salary ceilings are retained in the local requirements. The model receives a reduced requirements object for question generation. Redaction is best-effort. Recruiters must review extracted criteria and resolve ambiguities before publishing. Development mode is explicitly labelled and runs without an external model.

Stage 4 adds the recruiter workspace and editor. Stage 5 adds a separate candidate page for published flows. Each submitted answer is persisted on the backend. The browser remembers the application ID for resumption and candidates can enter it manually on another device. A failed save response triggers a check for an already saved answer before offering a retry.

Stage 6 separates deterministic eligibility checks from qualitative interpretation. Recruiters initiate evaluation after reviewing the external-processing notice. Only general open-ended question and answer pairs are sent to the configured AI service: Groq primary, with Gemini fallback after transient Groq failures. Evidence quotes must be exact substrings of the corresponding answer. This verifies quotation provenance, while recruiters remain responsible for interpreting the evidence. Model observations and uncertainty never override mandatory checks. Semantic relevance is scored independently and irrelevant or uncertain responses can reduce the result or require review.

Stage 7 runs the fictional Larkfield profiles through the same publishing, submission, rule and report services as ordinary applications. The demo uses a fixed, explicitly approved question set and labelled development evaluation. Its authored clear-yes fixture has an explicit scripted relevance result to demonstrate the pass path without representing it as model output; live screening remains conservative in development mode. The unrelated-brief workflow uses the configured drafting provider. A separate opt-in script verifies a synthetic live provider flow in a temporary database.

Stage 8 adds optional combined hosting for the built frontend and API, plus local Docker Compose packaging with a persistent SQLite volume. The container configuration is intended for demonstration. Production identity, retention, migrations and operational deployment remain future work.

The hosted deployment uses Vercel for the Vite build, Render for the FastAPI process and Supabase PostgreSQL for persistent storage. SQLAlchemy remains the persistence layer. SQLite remains the local default. The hosted database starts with new tables; local data is not transferred automatically. See deployment notes for operational limitations.
