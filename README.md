# veo-story-pipeline

Single-user pipeline that turns a one-line brief into a finished multi-scene video (Claude for
story/scenes, Gemini 3 Pro Image for character sheets/keyframes, Veo for rendering, ffmpeg to
assemble). See [CLAUDE.md](CLAUDE.md) for the full project brief, invariants, and milestone plan.

## Status

**M0 done** — repo skeleton, Compose, Alembic, CI. `docker compose up` builds; `GET /health`
returns 200; CI (ruff/mypy/pytest) is green on `main`.

## Local development

```bash
cp .env.example .env   # fill in ANTHROPIC_API_KEY / GEMINI_API_KEY when needed
docker compose up --build
curl localhost:8000/health
```

Note: `docker-compose.yml` maps Postgres to host port **5433** (not 5432), since a native
Postgres install may already be bound to 5432 on the host.

Python dev environment:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
ruff check .
mypy
pytest
```
