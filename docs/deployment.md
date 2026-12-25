# Deployment notes

## Hosted demonstration

Vercel serves the React build from `frontend`. Candidate links under `/screen/` resolve to the application entry point. Set `VITE_API_BASE_URL` to the Render API service origin before building.

Render runs `uvicorn app.main:app` from `backend`. The repository Blueprint is `render.yaml`. Configure `SCREENIQ_DATABASE_URL` with the Supabase PostgreSQL URL, `GROQ_API_KEY` for live AI and `SCREENIQ_FRONTEND_ORIGIN` with the Vercel origin. `SCREENIQ_AI_MODE=development` selects the labelled offline mode. Keep credentials in the hosting environment.

Supabase stores the hosted tables. Startup creates missing tables using SQLAlchemy. Existing SQLite records are not migrated. Future schema changes will need a migration process. Render free instances can sleep while idle.

Use fictional data for demonstrations. Recruiter identity and production data management remain outside the current implementation.

## Platform documentation

- [Vite on Vercel](https://vercel.com/docs/frameworks/frontend/vite)
- [FastAPI on Render](https://render.com/docs/deploy-fastapi)
- [Supabase PostgreSQL connections](https://supabase.com/docs/guides/database/connecting-to-postgres)
- [Render free service limits](https://render.com/docs/free)
