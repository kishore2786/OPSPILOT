# Contributing to OPSPILOT

1. Fork or branch from `main`.
2. Never commit `.env`, database files, uploaded attachments, or secrets.
3. Follow modular structure (`backend/app/api`, `backend/app/models`, `desktop/src/pages`).
4. Run all verification checks before opening a PR:
   - `pytest -v` in `backend/`
   - `npx tsc --noEmit && npx vitest run --environment jsdom && npm run build` in `desktop/`
5. Document schema changes with an Alembic migration (`alembic revision --autogenerate`).
6. Do not add covert monitoring or disable security controls.
