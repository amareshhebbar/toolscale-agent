# Implementation guide

How to clone, configure, run, test and deploy ToolScale Agent, and what every part does.

## 1. Prerequisites

| Tool | Version |
|---|---|
| Python | 3.11 or newer |
| Node.js | 20 or newer |
| git, curl | any |
| Docker | optional, for Compose |

## 2. Clone and install

```bash
git clone https://github.com/amareshhebbar/toolscale-agent.git
cd toolscale-agent
cp .env.example .env
make install
```

`make install` installs the backend package (`pip install -e "apps/api[dev]"`) and the web app (`npm install`).

## 3. Configure `.env`

| Variable | What to put | Where to get it |
|---|---|---|
| `GROQ_API_KEY` | Groq key | https://console.groq.com/keys |
| `AICREDITS_API_KEY` | AI Credits key | https://aicredits.in/dashboard/keys |
| `LLM_FALLBACKS` | `aicredits/<model id>` then optional `ollama/...`, comma separated | Model ids are on the AI Credits models page, for example `aicredits/deepseek/deepseek-chat` |
| `PAYPAL_MODE` | `sandbox` (real) or `mock` (offline) | |
| `PAYPAL_CLIENT_ID`, `PAYPAL_CLIENT_SECRET` | Sandbox app keys | developer.paypal.com, Apps and Credentials, Sandbox |
| `SANDBOX_TEST_CARD` | A sandbox Visa number, used only to seed demo captures | Developer Dashboard, Testing Tools, Card Generator |
| `EMBED_MOCK` | `1` runs the Stripe, GitHub, Twilio and Slack mock inside the API | |
| `SEED_ON_START` | `1` creates demo invoices and captures on first start | |
| `DATABASE_URL` | Postgres URL, or the default SQLite file for local use | Render, Supabase or Neon |
| `CHECKPOINT_URL` | Same Postgres URL, for LangGraph checkpoints. Empty uses SQLite | |
| `REDIS_URL` | `redis://` or `rediss://` URL | Your Redis provider |
| `REDIS_MAX_MB` | Memory limit the API keeps Redis under, default 24 (for a 30 MB plan) | |
| `RETRIEVAL_CACHE_TTL` | Seconds a cached retrieval result lives, default 1800 | |
| `VECTOR_STORE` | `pinecone`, `chroma` or `memory` | |
| `PINECONE_API_KEY` | Pinecone key. The index `toolscale-<dim>` is created automatically | app.pinecone.io |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` | Langfuse project keys. Host is `https://cloud.langfuse.com` (EU) or `https://us.cloud.langfuse.com` (US) | Langfuse project settings |
| `LANGSMITH_API_KEY`, `LANGSMITH_TRACING=true`, `LANGSMITH_PROJECT` | LangSmith key and project | smith.langchain.com settings |
| `PUBLIC_TRACES` | `1` makes each chat trace public and shows the link in the UI | |
| `JWT_SECRET` | Any long random string | `python3 -c "import secrets;print(secrets.token_urlsafe(48))"` |
| `GUEST_ENABLED` | `1` allows "Continue without login" | |
| `CORS_ORIGINS` | The web app URL | |
| `NEXT_PUBLIC_API_URL` | The API URL, read by the web app at build time | |

The backend reads `.env` from the repo root automatically. Never commit `.env`.

## 4. Get the API specs

The PayPal OpenAPI specs and a Postman collection are already in `specs/paypal`. Download the other services:

```bash
make specs
```

To use your own Postman export, either export from the Postman app (right click the collection, Export, v2.1) into `specs/paypal/postman/`, or use the Postman API:

```bash
export POSTMAN_API_KEY='PMAK-...'
curl -sS --fail -H "X-Api-Key: $POSTMAN_API_KEY" https://api.getpostman.com/collections | python3 -m json.tool | grep -E '"(name|uid)"'
curl -sS --fail -H "X-Api-Key: $POSTMAN_API_KEY" "https://api.getpostman.com/collections/<uid>" -o specs/paypal/postman/paypal_official.json
```

Every `*.json` file in `specs/paypal/postman/` is read, and duplicates with the OpenAPI specs are merged by method and path.

## 5. Build the registry, knowledge base and demo data

```bash
make ingest
make kb
toolscale seed-sandbox
```

| Command | What it does |
|---|---|
| `make ingest` | Parses all specs into 3,666 tools, tags side effects, saves them to the database and `data/tools.json`, and upserts vectors when the store is Pinecone or Chroma |
| `make kb` | Builds the RAG knowledge base from `kb/seed` and `kb/clean` |
| `make kb-fetch` | Downloads PayPal developer docs (robots.txt respected, 1 request per second) into `kb/clean`, then rebuilds |
| `toolscale seed-sandbox` | Creates 2 draft invoices, 1 sent invoice and 2 card orders with captures in your sandbox, and saves the ids so the example questions use real ids |
| `toolscale synth --tier t2000` | Writes 8 LLM generated user questions per tool, which improves retrieval and router training |

## 6. Run locally

Two terminals:

```bash
make api
make web
```

Open http://localhost:3000. With `EMBED_MOCK=1` the mock runs inside the API, so no third process is needed. Its pages are also visible at http://localhost:8000/mock/health.

To run the mock as its own process instead, set `EMBED_MOCK=0`, `MOCK_BASE_URL=http://localhost:8080`, then run `make mock`.

Command line only:

```bash
toolscale ask "Send an invoice for \$50 to bob@example.com for web design"
```

## 7. Test

```bash
make test
```

61 tests, about one minute. They stay on the development machine and are not part of the public repo. They need no keys and no network.

| File | Covers |
|---|---|
| `test_registry.py` | Postman and OpenAPI parsing, side effect tags, tiers |
| `test_retrieval.py` | Tokenizer, fusion, service router, search at 3,649 tools, cache |
| `test_executor.py` | OAuth token cache and refresh, PayPal error format, retries, idempotency, circuit breaker |
| `test_mock.py` | Invoice lifecycle, orders, captures, refunds, reporting rules, disputes |
| `test_stores.py` | Memory and Chroma stores, ONNX embedder and reranker, chunker, settings |
| `test_agent.py` | The three task prompts end to end, approve and reject, validation repair, 422 repair with new approval, RAG, System Search, clarify, multi turn memory |
| `test_api.py` | Signup and login, user isolation, SSE stream, approvals over HTTP, rate limit |
| `test_v2.py` | Postman API wrapper, AI Credits provider, embedded mock, sandbox seed, examples, guest mode, public trace holder |
| `test_eval.py` | Benchmark metrics and the safety gate |
| `test_redis.py` | Redis stats, guard and clear |

## 8. Benchmark

```bash
make eval
make eval-llm
```

| Command | What it measures |
|---|---|
| `make eval` | Tool selection for 5 strategies at 53, 118, 503, 2,003 and 3,649 tools, and the safety gate. Offline |
| `make eval-llm` | Adds the "all tools in the prompt" baseline and 14 end to end agent scenarios, using your LLM keys |

Results go to `eval/results/<run>/` (report, metrics, charts) and `eval/results/latest.json`, which the `/eval` page shows.

## 9. Train the router

1. Push the repo to GitHub as public.
2. Open https://www.kaggle.com/code, choose New Notebook, then File, Import Notebook, and pick `router/notebooks/train_router.ipynb`.
3. In the right panel, set the Accelerator to GPU T4 and turn Internet on.
4. In Add ons, Secrets, add `HF_TOKEN` (a HuggingFace write token) and optionally `GROQ_API_KEY`.
5. Run all cells, about 30 to 40 minutes. The notebook trains both models, exports int8 ONNX, runs the benchmark and pushes to HuggingFace as `AmareshHebbar/toolscale-retriever-onnx` and `AmareshHebbar/toolscale-reranker-onnx`.
6. Locally or in Docker, run `make models`. The API picks the models up automatically (`EMBEDDER=auto`, `RERANKER=auto`).
7. Run `make eval` and update the Results table in the README.

## 10. Docker Compose

```bash
docker compose up -d --build
docker compose --profile ollama up -d
docker compose --profile observability up -d
```

The default stack runs Postgres, Redis, Chroma, the mock, the API and the web app. The `observability` profile adds a local Langfuse on http://localhost:3001.

## 11. Deploy to Render (free)

The free layout is one API web service with the mock inside it, one static site for the web app, and a free Postgres database. Render gives 750 free instance hours per month, which covers one always awake service.

1. Push the repo to GitHub.
2. In Render, choose New, then Blueprint, pick the repo. Render reads `render.yaml`.
3. Fill the secret values: PayPal keys, `SANDBOX_TEST_CARD`, `REDIS_URL`, `PINECONE_API_KEY`, `GROQ_API_KEY`, `AICREDITS_API_KEY`, `LLM_FALLBACKS`, Langfuse and LangSmith keys.
4. After the first deploy, set `CORS_ORIGINS` on `toolscale-api` to the web URL, and `NEXT_PUBLIC_API_URL` on `toolscale-web` to the API URL. Redeploy the web site.
5. The API seeds the sandbox demo data on first start. To seed again, open the API service Shell in Render and run `toolscale seed-sandbox`.

Render free Postgres expires after 30 days. For longer, point `DATABASE_URL` and `CHECKPOINT_URL` at Supabase or Neon.

### Keep the API awake

Free web services sleep after 15 minutes without traffic.

1. In GitHub, open Settings, Secrets and variables, Actions, and add the secret `API_URL` with the API URL.
2. The workflow `.github/workflows/keepalive.yml` pings `/health` every 10 minutes.

GitHub can delay scheduled jobs. For a precise timer, also add a free job on https://cron-job.org that calls `https://<api>/health` every 10 minutes.

## 12. Redis memory

The free Redis plan has 30 MB. Keys use the `ts:` prefix:

| Keys | What | Cleared automatically |
|---|---|---|
| `ts:ret:*` | Retrieval cache, 30 minute TTL | Yes, first |
| `ts:rl:*` | Rate limit counters, 70 second TTL | Yes, second |
| `ts:paypal:token:*` | PayPal OAuth token | No |
| `ts:demo:*` | Seeded demo ids for the example questions | No |

Every 5 minutes the API checks memory. Above `REDIS_MAX_MB` it clears the retrieval cache, then the rate limits if still needed. `GET /cache/stats` shows current usage.

Manual commands:

```bash
toolscale redis
toolscale redis --guard
toolscale redis --clear cache
toolscale redis --clear ratelimits
toolscale redis --clear demo
toolscale redis --clear all
```

After `--clear demo` or `--clear all`, run `toolscale seed-sandbox` so the example questions get ids again.

In the Redis Cloud console, also set the database eviction policy to `volatile-lru`, so Redis itself drops keys with a TTL first if it ever fills up.

## 13. What every folder does

| Path | What it does |
|---|---|
| `apps/api/toolscale/registry` | Postman and OpenAPI parsers, `ToolSpec` model, side effect tagging, tiers, internal tools |
| `apps/api/toolscale/retrieval` | Tokenizer, BM25, embedders (hash, sentence transformers, ONNX), rerankers, vector stores (memory, Chroma, Pinecone), tool index, service router, synthetic queries, cache |
| `apps/api/toolscale/agent` | LangGraph graph, prompts, argument validation and coercion |
| `apps/api/toolscale/execution` | Generic HTTP executor, PayPal OAuth token manager, circuit breaker |
| `apps/api/toolscale/internal_tools` | `rag_search`, `system_search`, `compute` |
| `apps/api/toolscale/kb` | Markdown chunker, knowledge base search, docs fetcher, seed docs from specs |
| `apps/api/toolscale/mock` | Stateful PayPal mock and schema driven mock for every other service |
| `apps/api/toolscale/demo` | Sandbox seed and the example questions served to the UI |
| `apps/api/toolscale/api` | FastAPI routes, JWT and guest auth, SSE runner with trace links |
| `apps/api/toolscale/db` | SQLAlchemy models, Postgres repository, in memory repository for guests |
| `apps/api/toolscale/llm` | OpenAI compatible httpx client with provider fallback, AI Credits provider, fake LLM for tests |
| `apps/api/toolscale/evals` | Benchmark runner, metrics and charts |
| `apps/api/toolscale/cli.py` | `toolscale` command |
| `apps/api/tests` | Test suite |
| `apps/web` | Next.js app: chat, trace panel, approval cards, examples, tools explorer, eval page |
| `router` | Data builder, retriever and reranker training, ONNX export, Kaggle notebook |
| `eval/datasets` | Hand labelled tool selection questions and end to end scenarios |
| `kb/seed` | Knowledge base shipped with the repo |
| `specs` | PayPal specs, Postman collection, `sources.yaml`, side effect overrides |
| `scripts` | Spec download, model download, container start |
| `.github/workflows` | Keep awake job |

## 14. Command reference

| Command | What it does |
|---|---|
| `make install` | Install backend and web |
| `make specs` | Download Stripe, GitHub, Slack and Twilio specs |
| `make ingest` | Build the tool registry and vectors |
| `make kb` / `make kb-fetch` | Build the knowledge base / also crawl docs |
| `toolscale seed-sandbox` | Create demo data in the PayPal sandbox |
| `toolscale redis` | Redis stats, guard and clear |
| `make api` / `make web` / `make mock` | Run the API / web app / standalone mock |
| `toolscale ask "..."` | Chat from the terminal |
| `make test` | Run the tests |
| `make eval` / `make eval-llm` | Run the benchmark offline / with LLM |
| `make synth` | Generate synthetic questions per tool |
| `make models` | Download the fine tuned ONNX models |
| `make up` / `make down` | Docker Compose up / down |

## 15. Troubleshooting

| Problem | Fix |
|---|---|
| Chat says all LLM providers failed | Check `GROQ_API_KEY`, and that `LLM_FALLBACKS` has a valid AI Credits model id |
| PayPal 401 in sandbox | Check the client id and secret are from the Sandbox tab, not Live |
| `seed-sandbox` created no captures | Set `SANDBOX_TEST_CARD`, and make sure the sandbox app has Advanced Credit and Debit Card Payments enabled |
| Transaction search returns nothing | New sandbox transactions take up to 3 hours to appear in reporting |
| Web app cannot reach the API | `NEXT_PUBLIC_API_URL` is set at build time, so redeploy the web site after changing it. Also check `CORS_ORIGINS` |
| First request is slow on Render | The free service was asleep. Set up the keep awake job |
