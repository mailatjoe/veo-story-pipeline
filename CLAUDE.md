# CLAUDE.md — veo-story-pipeline

Project brief and working agreement. Read this fully before writing any code.

---

## 1. What we are building

A single-user platform that turns a one-line brief into a finished multi-scene video.

Pipeline:

1. **Story** — an LLM generates a short narrative from a user brief.
2. **Scene breakdown** — an LLM decomposes it into a structured shot list.
3. **Character sheets** — Gemini 3 Pro Image ("Nano Banana Pro") generates 4–6 reference images per character.
4. **Keyframes** — one conditioned still per shot, using the character refs.
5. **Render** — Veo image-to-video, one clip per shot, ~8–10s each.
6. **Assemble** — ffmpeg concatenates clips into the final video.

Two human approval gates sit between these steps (see §4).

**Text model choice.** Steps 1–2 (story, scene breakdown) run on a user-selectable text model,
chosen per run from three providers — OpenAI (default; all current models), Google Gemini (all
current text models), Anthropic (Haiku / Sonnet / Opus / Fable). See §4.8. Steps 3–5 are not
provider-selectable: character sheets/keyframes always use Gemini 3 Pro Image, video always
uses Veo (§5).

**Important:** Google Flow has no official API. All Google generation goes through the **Gemini Developer API** (API-key auth). Do not use Vertex AI, GCS URIs, or Application Default Credentials in this build — reference images are passed as bytes.

---

## 2. Working agreement (read carefully)

- **Ask before creating or modifying files.** Propose the change, wait for approval.
- **Ask before running code** that spends money (any Gemini or Veo call).
- **Work milestone by milestone** (§8). Do not jump ahead. Finish and verify M*n* before starting M*n+1*.
- **Do not mock the paid APIs.** When we test generation, we test against the real endpoints with the cheapest model tier. Mocks hide latency, quota, and cost behaviour — the three things most likely to break this.
- **Build M3 before M4.** Prove the expensive render path works in a terminal before splitting into API + worker.
- **Push back.** If a request conflicts with an invariant in §4, say so rather than complying.
- **No speculative abstraction.** If it is not in this document, do not build it.

---

## 3. Scope

**In scope (v1):** single user, local Docker Compose, Postgres, minimal web UI, GitHub repo with CI, user-selectable text-generation provider/model (OpenAI default, Gemini/Anthropic alternatives, §4.8).

**Explicitly out of scope:** multi-tenancy, authentication beyond a static token, billing, user-generated prompt moderation, generated audio/music, cloud deployment, Terraform, Kubernetes, parallel render fan-out.

**Preserved for later:** an `owner_id` column on every table and three interface seams (§5) so the above can be added without a rewrite.

---

## 4. Design invariants

These are non-negotiable. Everything else is a preference.

### 4.1 Idempotency before every paid call

Each shot gets a deterministic key:

```
sha256(scene_id + shot_prompt + sorted(ref_image_hashes) + model_version)
```

Before submitting to Veo, check whether an artifact exists for that key. If yes, reuse it. A resumed or re-run pipeline must never re-purchase an identical shot. This is the single highest-value rule in the codebase — Veo bills per second of output.

### 4.2 Last-frame chaining

Veo caps at ~10 seconds per generation. To cross that boundary without visible cuts, extract the final frame of clip *N* and use it as the conditioning image for shot *N+1*.

Consequence: **the render loop is sequential, not parallel.** Do not fan out shots concurrently. Continuity forces ordering, and wall-clock time is the accepted cost.

### 4.3 Submit and suspend

Veo returns a long-running operation ID, not a video. Never block a thread waiting for a render.

- The submit node persists the operation ID and ends.
- A separate poller sweeps open operations on an interval.
- The graph resumes from its checkpoint when operations complete.

A 12-shot video is 20+ minutes of wall time. The process must survive a terminal closing.

### 4.4 Approval gates

Two LangGraph `interrupt()` points:

- **Gate 1 — after scene breakdown.** Scene plans are free to regenerate; renders are not. Nothing paid happens before this gate clears.
- **Gate 2 — after keyframes.** Images are cheap; video is not. Last chance to catch drift before spend.

In M1–M3 these are terminal prompts. In M4+ they resume via an HTTP POST.

### 4.5 Portability without abstraction layers

Portability comes from **container boundaries and three interfaces**, not from a cloud-agnostic wrapper library.

Define Python `Protocol`s in `src/ports/` for exactly:

- `BlobStore` — local filesystem impl now; S3/GCS adapters later
- `Queue` — Postgres-backed impl now; SQS/Pub-Sub later
- `Secrets` — `.env` impl now; Secret Manager later

Everything else stays concrete. Do not add cloud SDK dependencies in v1.

**Deliberate exception:** the text-generation step (story, scene breakdown) gets one additional
thin interface — `LLMClient` in `src/pipeline/clients/llm.py` — so the user can pick Anthropic,
OpenAI, or Gemini per run (§4.8). This is a product requirement, not speculative portability:
it is scoped to exactly the text-generation call, not a general wrapper over every SDK. Image
generation (Gemini 3 Pro Image) and video (Veo) are still called directly and are not
provider-selectable.

### 4.6 Portable persistence

Plain SQLAlchemy + Alembic. No cloud-specific Postgres extensions. The schema must run unmodified on local Postgres, Cloud SQL, and RDS.

### 4.7 Budget ceiling

Every paid node writes a cost row. Each run carries a budget cap enforced **inside the render node**, not in the UI. Exceeding it halts the run.

### 4.8 Text-model selection

The story and scene-breakdown nodes call a single `LLMClient` Protocol
(`src/pipeline/clients/llm.py`) with one concrete adapter per provider:

- `openai_text.py` — OpenAI SDK. Catalog fetched live via `GET /v1/models` at request time.
- `gemini_text.py` — `google-genai` SDK. Catalog fetched live via `client.models.list()`.
- `claude.py` — Anthropic SDK. Curated list: Haiku, Sonnet, Opus, Fable.

Rules:

- **Never hardcode a model catalog for OpenAI or Gemini.** Their catalogs change often; list
  them live and let the caller (CLI flag now, HTTP field in M4+, UI dropdown in M5) pick one.
  Anthropic's curated four-name list in `config/models.yaml` is the one static exception,
  since "Fable" isn't discoverable through a generic list-models call. OpenAI and Gemini each
  also get a single pinned `default_model` in `config/models.yaml` purely so the zero-flag
  case works — that one id, not the whole catalog, is the exception.
- Provider + model id are stored per run (`runs.text_provider`, `runs.text_model`, §7) so a
  resumed run keeps using what it started with.
- **Default provider is OpenAI** (if the caller specifies nothing) — the one with a working,
  live-verified key as of M1. Gemini is intended to be the no-extra-billing default long-term
  (same Gemini Developer API key already required for images/Veo) but is currently blocked:
  its project has no Cloud Billing linked, which forces a hard 0-quota on every model, Flash
  included. Anthropic is blocked on insufficient account credit. Both stay selectable — CLI
  flag now, dropdown in M5 — and either can become the default again once unblocked; this is
  an operational default, not an architectural one.
- This selection never touches image/video generation — those stay hardcoded to Gemini 3 Pro
  Image and Veo per §5, no provider switch there.
- M1–M4 expose this as a CLI flag / API field; the dropdown UI itself is M5 work (§8) — do not
  build the picker widget before M5, only the client + storage it depends on.

---

## 5. Stack

| Layer | Choice |
|---|---|
| Language | Python 3.12 |
| Orchestration | LangGraph + `langgraph-checkpoint-postgres` |
| Story / scenes | user-selectable — `openai` (default), `google-genai`, and `anthropic` SDKs (§4.8) |
| Images | `google-genai` SDK — Gemini 3 Pro Image |
| Video | `google-genai` SDK — Veo (image-to-video) |
| API | FastAPI |
| DB | Postgres 16, SQLAlchemy 2.x, Alembic |
| Media | ffmpeg via subprocess |
| UI | Vite + React + TypeScript, served as static build by FastAPI |
| Local runtime | Docker Compose |
| CI | GitHub Actions → ruff, mypy, pytest; image build to GHCR |

Use **Veo Fast** for all iteration. Escalate to full Veo only on approved final renders.

---

## 6. Folder structure

```
veo-story-pipeline/
├── CLAUDE.md                     # this file
├── README.md
├── docker-compose.yml            # postgres + api + worker + web
├── Dockerfile.app                # api + worker (shared image)
├── Dockerfile.media              # ffmpeg-heavy image
├── pyproject.toml
├── .env.example                  # ANTHROPIC_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY, DATABASE_URL, APP_TOKEN
├── .gitignore                    # data/, .env, *.mp4, *.png
│
├── .github/workflows/
│   ├── ci.yml                    # ruff + mypy + pytest on PR
│   └── build.yml                 # build & push images to GHCR
│
├── alembic/
│   ├── env.py
│   └── versions/
│
├── config/
│   ├── settings.py               # pydantic-settings, env-driven
│   └── models.yaml               # model ids, veo fast|full, $/sec rates
│
├── src/
│   ├── pipeline/
│   │   ├── graph.py              # node wiring, edges, interrupts
│   │   ├── state.py              # typed graph state
│   │   ├── nodes/
│   │   │   ├── story.py
│   │   │   ├── scenes.py         # → structured shot list
│   │   │   ├── characters.py
│   │   │   ├── keyframes.py
│   │   │   ├── render.py         # submit + poll + chain
│   │   │   ├── assemble.py
│   │   │   └── gates.py
│   │   ├── clients/
│   │   │   ├── llm.py            # LLMClient Protocol (§4.8)
│   │   │   ├── claude.py
│   │   │   ├── openai_text.py
│   │   │   ├── gemini_text.py
│   │   │   ├── gemini_image.py
│   │   │   └── veo.py            # LRO submit / poll
│   │   ├── media/
│   │   │   ├── ffmpeg_ops.py     # concat, probe, frame extract
│   │   │   └── continuity.py     # last-frame chaining
│   │   └── prompts/
│   │       ├── story_system.md
│   │       ├── scene_breakdown.md
│   │       ├── character_sheet.md
│   │       └── shot_prompt.md
│   │
│   ├── ports/                    # the portability seam (§4.5)
│   │   ├── blob.py               # Protocol + LocalBlobStore
│   │   ├── queue.py              # Protocol + PgQueue
│   │   └── secrets.py            # Protocol + EnvSecrets
│   │
│   ├── adapters/                 # empty until we deploy
│   │   ├── aws/
│   │   └── gcp/
│   │
│   ├── store/
│   │   ├── models.py             # SQLAlchemy — owner_id on every table
│   │   ├── repo.py
│   │   ├── idempotency.py        # shot hash → artifact lookup
│   │   └── cost.py               # ledger + budget enforcement
│   │
│   ├── api/
│   │   ├── main.py               # FastAPI app, serves web/dist
│   │   ├── routes/
│   │   │   ├── runs.py
│   │   │   ├── gates.py
│   │   │   ├── media.py
│   │   │   └── health.py
│   │   └── deps.py               # auth stub → static APP_TOKEN
│   │
│   └── worker/
│       ├── main.py               # claims jobs, executes graph
│       └── poller.py             # Veo LRO sweep
│
├── web/
│   ├── package.json
│   ├── vite.config.ts
│   └── src/
│       ├── pages/                # New, Run, Approve, Library
│       └── api/client.ts
│
├── infra/
│   ├── gcp/                      # cloudrun.yaml — later
│   └── aws/                      # apprunner.yaml — later
│
├── scripts/
│   ├── run_cli.py                # M1–M3 entrypoint
│   ├── resume.py
│   ├── prune.py                  # reclaim disk
│   └── cost_report.py
│
├── data/                         # gitignored
│   └── runs/{run_id}/
│       ├── manifest.json
│       ├── characters/
│       ├── keyframes/
│       ├── clips/
│       ├── lastframes/
│       └── final/
│
└── tests/
```

---

## 7. Data model

All tables carry `owner_id` (defaulted to the single user) and `created_at`.

| Table | Key columns |
|---|---|
| `runs` | id, brief, status, text_provider, text_model, budget_cap_usd, cost_total_usd |
| `characters` | run_id, name, canonical_description, ref_uris[] |
| `scenes` | run_id, seq, shot_prompt, continuity_note, keyframe_uri, status |
| `shots` | scene_id, idempotency_key, veo_operation_id, clip_uri, duration_s, cost_usd, attempt, status |
| `cost_events` | run_id, node, model, units, unit_cost, total |
| `jobs` | run_id, type, state, claimed_at, attempts (Postgres queue) |

Two logical schemas, one database: LangGraph owns its checkpointer tables, we own ours. Do not couple them.

---

## 8. Milestones

Complete in order. Each has an explicit exit test.

| # | Goal | Done when |
|---|---|---|
| **M0** | Repo skeleton, Compose, Alembic, CI | `docker compose up` runs; `GET /health` returns 200; CI passes on a PR |
| **M1** | Story + scene breakdown → Postgres | `scripts/run_cli.py "a brief" [--provider openai\|gemini\|anthropic] [--model ...]` (default provider: openai) persists a structured shot list via the selected `LLMClient` adapter; no images generated |
| **M2** | Character sheets + keyframes | Refs and keyframes on disk; re-running the same run hits the idempotency cache and spends nothing |
| **M3** | Veo submit / poll / chain / assemble | One 3-shot video produced end-to-end from CLI, with visible continuity across cuts |
| **M4** | API + worker split | Run triggered via HTTP; gates resume via POST; graph survives a worker restart |
| **M5** | Web UI | Submit (incl. provider/model dropdown, §4.8) → approve plan → approve keyframes → watch status → download |
| **M6** | Cost ledger + budget cap | Per-run spend visible; exceeding the cap halts mid-run |

---

## 9. Conventions

- **Migrations:** every schema change is an Alembic revision. Never edit a database by hand.
- **Config:** all settings via environment variables through `config/settings.py`. No hardcoded model IDs or paths, except Anthropic's curated four-name list (§4.8), which lives in `config/models.yaml`.
- **Prompts:** live in `src/pipeline/prompts/*.md`, loaded at runtime. Never inline a prompt in Python.
- **Structured output:** scene breakdown returns validated JSON (Pydantic), not prose. Everything downstream keys off it.
- **Logging:** structured, always tagged with `run_id` and `shot_id`.
- **Git:** feature branch per milestone, conventional commits, PR into `main`. CI must be green to merge.
- **Never commit:** `.env`, anything under `data/`, API keys, generated media.

---

## 10. Confirm before starting

1. Veo and Gemini 3 Pro Image quota is available and enabled for the API key, in region.
   `OPENAI_API_KEY` is only required if/when the OpenAI text-model option (§4.8) is actually used.
2. Repo visibility decided (public vs private) — affects how prompt assets are handled.
3. ffmpeg available locally (or accept that all media ops run in `Dockerfile.media`).
4. Disk headroom: generated video accumulates fast; `scripts/prune.py` matters earlier than it seems.

---

## 11. Known hard parts

Ranked by how much time they will actually consume:

1. **Visual continuity.** Making ten chained clips look like one scene — consistent lighting, wardrobe, face — is harder than the entire orchestration layer. Expect most iteration here.
2. **Veo latency and quota.** Renders take minutes and quota is finite. Design for failure and resume, not for throughput.
3. **Cost drift.** Rejected takes are invisible in the output and very visible on the bill. The ledger is not optional.

Start at **M0**.
