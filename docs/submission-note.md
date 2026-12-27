# Builder exercise submission note

## Scenario and user

ScreenIQ implements Scenario A: a recruiter turns a hiring brief into an editable screening chat, then reviews evidence-backed candidate outcomes.

## Decisions made

- The Larkfield Bank Customer Service Officer brief becomes five recruiter-editable questions, within the requested maximum.
- English is mandatory; Mandarin is preferred. Rotating and weekend shifts are a hard requirement. The one-year bank experience exception is retained; the experience conflict and four-week start preference are surfaced for recruiter resolution.
- Salary is collected privately and compared with the internal S$3,200 ceiling. The ceiling is withheld from candidate-facing question generation.
- Age is excluded. Freshers remain eligible where the recruiter resolves the brief to permit them.
- Deterministic rules handle eligibility; AI evidence and relevance assessments support recruiter review. Unknown or awkward cases remain reviewable rather than being silently treated as passes.

## Demo and omissions

The fictional demo runs a clear yes, a clear no, and an awkward case through the shared publish, candidate response, rules, and report services. The clear-yes fixture is marked as scripted demo relevance; it is not presented as a live model judgment. Scenario B, real hiring use, identity and access management, retention controls, and managed production migrations are outside this prototype.

## AI use and correction

Prompts are in `backend/app/ai/prompts.py`. Groq is primary and Gemini is the configured fallback after transient Groq failures. Gemini initially returned unavailable-model HTTP 404 and malformed structured evaluation output. The model default was corrected, provider JSON schema and local validation were tightened, and answer mapping was changed to numeric source indexes with a bounded repair attempt. The failure and correction are logged in `docs/ai-usage-log.md`.

## Verification and next steps

From the project root, run `backend\.venv\Scripts\python.exe -m pytest backend/tests -q`, then run `npm run build` from `frontend`. Verified: 113 backend tests passed with one deprecation warning; the frontend TypeScript and Vite production build passed. Results are recorded in `docs/test-results.md`. Before production use, add recruiter authentication and authorization, retention/deletion controls, database migrations, and a privacy review; validate all criteria and model evidence with recruiters.
