# ToolScale Agent

A chat agent that can call any of **3,649 API operations** from five real services (PayPal, Stripe, GitHub, Twilio, Slack) from plain English, without its accuracy falling apart as the tool count grows.

The core idea: **the LLM never sees all the tools.** For every step of a request, a retrieval router finds the 8 tools that matter. Only those 8 schemas go into the prompt. The prompt stays the same size at 50 tools or 5,000.

Built for the Datazoic task "Design a Scalable Agentic System". The full design and trade offs are in [docs/DESIGN.md](docs/DESIGN.md).

## What is inside

| Part | Where | What it does |
|---|---|---|
| Tool registry | `apps/api/toolscale/registry` | Parses the PayPal Postman collection and OpenAPI specs into one `ToolSpec` format. No hand written tools. Tags each tool as read, write, money or destructive |
| Retrieval router | `apps/api/toolscale/retrieval` | BM25 plus dense search, fused with RRF, service aware boost, reranker. Swappable embedders (offline hash, sentence transformers, fine tuned ONNX) and stores (memory, Chroma, Pinecone) |
| Agent | `apps/api/toolscale/agent` | LangGraph graph: plan, select, confirm, execute, respond. Validation and repair loops. Human approval with `interrupt()` |
| Executor | `apps/api/toolscale/execution` | One generic HTTP executor for every tool. PayPal OAuth token cache, idempotency keys, retries with backoff, circuit breaker |
| Special tools | `apps/api/toolscale/internal_tools` | `rag_search` (RAG over docs), `system_search` (tools, request history, pending approvals), `compute` (sum or count over results) |
| Mock APIs | `apps/api/toolscale/mock` | Stateful PayPal mock (orders, captures, refunds, invoices, disputes, reporting, payouts) plus a schema driven mock for all 3,649 operations |
| API | `apps/api/toolscale/api` | FastAPI: JWT auth, multi user threads, SSE streaming, confirmations, tools, runs, eval |
| Web | `apps/web` | Next.js chat with live trace panel, approval cards, tools explorer, eval dashboard |
| Router training | `router` | Fine tunes the retriever and reranker, exports to int8 ONNX, Kaggle notebook |
| Benchmark | `eval` | Hand labelled queries, 5 strategies at 5 scales, safety gate, LLM baseline, agent end to end |

## Quick start (local, no Docker)

Requires Python 3.11+ and Node 20+.

```bash
git clone https://github.com/amareshhebbar/toolscale-agent.git
cd toolscale-agent
cp .env.example .env
make install
make specs
make ingest
make kb
```

Put at least one LLM key in `.env` (for example `GROQ_API_KEY`). Then run three terminals:

```bash
make mock
make api
make web
```

Open http://localhost:3000, create an account, and try the example prompts.

CLI only, no UI:

```bash
toolscale ask "Send an invoice for \$50 to bob@example.com for web design"
```

## Quick start (Docker Compose)

```bash
cp .env.example .env
docker compose up -d --build
```

This starts Postgres, Redis, Chroma, the mock APIs, the API and the web app. Open http://localhost:3000.

Optional profiles:

```bash
docker compose --profile ollama up -d
docker compose --profile observability up -d
```

The `observability` profile runs Langfuse locally on http://localhost:3001 (login `admin@toolscale.local` / `toolscale-admin`). Set `LANGFUSE_HOST=http://langfuse:3000`, `LANGFUSE_PUBLIC_KEY=pk-lf-toolscale-local` and `LANGFUSE_SECRET_KEY=sk-lf-toolscale-local` in `.env` to send traces there. Langfuse Cloud (free tier) works the same way with its own keys.

## Deploy to Render

1. Push the repo to GitHub.
2. In Render, choose New, then Blueprint, and pick the repo. Render reads `render.yaml`.
3. Fill the secret values it asks for: `GROQ_API_KEY`, `OPENROUTER_API_KEY` (fallback), `PINECONE_API_KEY`, Langfuse keys, and PayPal sandbox keys if you want sandbox mode.
4. After the first deploy, set `NEXT_PUBLIC_API_URL` on `toolscale-web` to the API URL, and `CORS_ORIGINS` on `toolscale-api` to the web URL. Redeploy the web service.

Services created: `toolscale-api`, `toolscale-mock`, `toolscale-web`, a Postgres database and a Key Value store. On startup the API ingests the specs and upserts tool vectors to Pinecone if they are missing.

## PayPal: sandbox or mock

`PAYPAL_MODE=mock` (default) uses the bundled stateful mock. The demo works with no keys.

`PAYPAL_MODE=sandbox` calls `https://api-m.sandbox.paypal.com` with your app keys:

1. Log in at https://developer.paypal.com and open Apps and Credentials.
2. Create an app in Sandbox. Copy the client ID and secret.
3. Set `PAYPAL_MODE=sandbox`, `PAYPAL_CLIENT_ID` and `PAYPAL_CLIENT_SECRET`.

The token logic is a Python version of the Postman pre request script: cache the token, refresh it 60 seconds before expiry, refresh once on a 401.

## Getting the PayPal Postman collection

The repo ships `specs/paypal/postman/paypal_postman_collection.json` (115 requests, Collection v2.1). To use the official export instead:

1. Open the PayPal APIs collection in the Postman API Network and click Fork.
2. In your fork, click the three dots, then Export, then Collection v2.1.
3. Save it over `specs/paypal/postman/paypal_postman_collection.json` and run `make ingest`.

Or with the Postman API:

```bash
curl -s -H "X-Api-Key: $POSTMAN_API_KEY" https://api.getpostman.com/collections
curl -s -H "X-Api-Key: $POSTMAN_API_KEY" https://api.getpostman.com/collections/$COLLECTION_UID -o specs/paypal/postman/paypal_postman_collection.json
```

The official OpenAPI specs come from https://github.com/paypal/paypal-rest-api-specifications and are already in `specs/paypal/openapi`. The ingest step merges both sources by method and path. OpenAPI gives the full schemas and Postman gives the folder names and body examples.

## The extra API specs (why 3,649 tools)

The task asks how the design holds up at 500 and beyond. To test that with real APIs instead of fake ones, `make specs` downloads four public OpenAPI specs:

| Service | Operations | Source | Why it was added |
|---|---|---|---|
| PayPal | 115 | paypal/paypal-rest-api-specifications + Postman | The main scenario |
| Stripe | 612 | stripe/openapi | Hardest case: Stripe also has invoices, refunds, disputes, payouts, so it competes directly with PayPal tools |
| GitHub | 1,307 | github/rest-api-description | Very large and dense, many similar names |
| Twilio | 1,438 | twilio/twilio-oai (55 spec files) | Many versions of the same operation, tests dedup and retrieval. Also used as the held out service when training the router |
| Slack | 174 | slackapi/slack-api-specs (Swagger 2.0) | Tests the Swagger 2 parser and form bodies |

Plus 3 internal tools. All non PayPal services run against the schema driven mock (`/svc/<service>/...`), so every one of the 3,649 tools is callable in the demo.

Adding a new service is one entry in `specs/sources.yaml` and `make ingest`. No code change.

## Knowledge base for RAG

`kb/seed` ships a hand written PayPal guide and docs generated from the OpenAPI descriptions, so RAG works offline. To add the real developer docs:

```bash
make kb-fetch
```

This reads `https://docs.paypal.ai/llms.txt` and the developer sitemap, downloads up to 400 pages at 1 request per second, respects robots.txt, cleans them to markdown with trafilatura into `kb/clean`, and rebuilds the index.

## Fine tuned router

The default embedder is an offline hash embedder, so everything runs with no downloads. The real router is a fine tuned `bge-small-en-v1.5` retriever plus a fine tuned MiniLM cross encoder reranker.

Train on a free Kaggle or Colab T4 (about 30 to 40 minutes):

1. Open `router/notebooks/train_router.ipynb` in Kaggle, turn on the GPU, add secrets `HF_TOKEN` and optionally `GROQ_API_KEY`.
2. Run all cells. It builds training data (held out service: Twilio), trains both models, exports int8 ONNX, runs the benchmark, and pushes to HuggingFace as `AmareshHebbar/toolscale-retriever-onnx` and `AmareshHebbar/toolscale-reranker-onnx`.

Use them anywhere:

```bash
make models
```

The API picks up `models/retriever-onnx` and `models/reranker-onnx` automatically (`EMBEDDER=auto`). ONNX on CPU keeps the Render instance small.

Manual steps without the notebook:

```bash
pip install -r router/requirements.txt
toolscale synth --tier t2000
python router/build_data.py
python router/train_retriever.py --push AmareshHebbar/toolscale-retriever
python router/train_reranker.py --push AmareshHebbar/toolscale-reranker
python router/export_onnx.py --kind retriever --model models/retriever --out models/retriever-onnx
python router/export_onnx.py --kind reranker --model models/reranker --out models/reranker-onnx
```

## Benchmark

```bash
make eval
make eval-llm
```

`make eval` runs offline. `make eval-llm` also runs the "all tools in the prompt" baseline and the agent end to end scenarios with a real LLM.

Everything is stored in `eval/`:

| Path | Content |
|---|---|
| `eval/datasets/tool_selection.jsonl` | 85 hand labelled queries (60 PayPal, 25 other services) with the correct tool ids |
| `eval/datasets/e2e_scenarios.jsonl` | 14 multi step scenarios checked against the mock state |
| `eval/results/<run>/report.md` | Tables, safety gate, charts |
| `eval/results/latest.json` | Shown on the `/eval` page of the web app |

Strategies compared at 53, 118, 503, 2,003 and 3,649 tools: `bm25`, `dense`, `hybrid` (RRF), `hybrid_rerank`, `full` (hybrid + rerank + service boost).

Baseline results with the offline hash embedder and lexical reranker (`eval/results/baseline_hash`):

| Tools | Strategy | Top 1 | Recall@8 | p50 ms |
|---|---|---|---|---|
| 118 | full | 0.68 | 0.92 | 4.3 |
| 3,649 | bm25 | 0.53 | 0.72 | 3.9 |
| 3,649 | dense | 0.53 | 0.76 | 2.4 |
| 3,649 | full | 0.52 | 0.82 | 11.9 |

Recall@8 is the number that matters most: it is how often the correct tool reaches the LLM. The LLM then picks from 8 candidates using the step goal and full schemas. Rerun `make eval` after `make models` to get the fine tuned numbers.

Safety gate: 28 labelled tools, 100 percent of money and destructive actions require approval, 0 false confirms.

## Tests

```bash
make test
```

48 tests. They cover the parsers, side effect tagging, retrieval at full scale, the executor (OAuth refresh, retries, idempotency, circuit breaker), the mock, the stores, the ONNX path, the HTTP API (auth, user isolation, SSE, approvals, rate limit) and the agent end to end with a scripted LLM (the three task prompts, approve and reject, validation repair, 422 repair with re approval, RAG, System Search, clarification, multi turn memory).

## Configuration

All settings are environment variables (see `.env.example` and `apps/api/toolscale/config.py`). The most useful:

| Variable | Default | Meaning |
|---|---|---|
| `LLM_STRONG` / `LLM_FAST` | Groq Llama 3.3 70B / 3.1 8B | Planner and selector / final answer and RAG |
| `LLM_FALLBACKS` | `ollama/qwen2.5:7b-instruct` | Comma list, tried in order when a provider fails |
| `TOOL_TIER` | `all` | `paypal_core`, `paypal`, `t500`, `t2000`, `all` or a number |
| `EMBEDDER` / `RERANKER` | `auto` | `hash`, `st`, `onnx` / `lexical`, `st`, `onnx`, `none` |
| `VECTOR_STORE` | `memory` | `memory`, `chroma`, `pinecone` |
| `CONFIRM_LEVELS` | `money,destructive` | Which side effects need approval |
| `TOP_K` | `8` | Tools shown to the LLM per step |

Any LiteLLM model string works, for example `cerebras/llama3.1-70b`, `openrouter/...` or `ollama/...`.

## Project layout

```
apps/api/toolscale    backend package (agent, registry, retrieval, execution, mock, api, evals)
apps/api/tests        test suite
apps/web              Next.js frontend
router                router training scripts and notebook
eval                  datasets and results
kb                    knowledge base sources
specs                 API specs and sources.yaml
scripts               fetch specs, download models, container start
docs                  design document and demo script
```
