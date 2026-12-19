# ToolScale Agent

**Ask in plain English. The agent picks the right API out of 3,666 and calls it for you.**

Built for the Datazoic task "Design a Scalable Agentic System".

| What | Link |
|---|---|
| Live demo (no login needed) | https://toolscale-web.onrender.com |
| Benchmark page | https://toolscale-web.onrender.com/eval/ |
| API health | https://toolscale-api.onrender.com/health |
| API reference (Swagger) | https://toolscale-api.onrender.com/docs |
| Task dataset (PayPal Postman collection) | https://www.postman.com/paypal/paypal-public-api-workspace/collection/ujhlb45/paypal-apis |
| Design document | [docs/DESIGN.md](docs/DESIGN.md) |
| Setup, test and deploy guide | [docs/IMPLEMENTATION.md](docs/IMPLEMENTATION.md) |

The demo runs on a free server. If nobody used it for a while, the first request can take up to a minute while it wakes up.

[Screenshot Photos](#screenshots)

## In one minute

**The problem.** An AI assistant can use tools, like "send an invoice" or "refund a payment". With 10 tools, you can show the AI all of them and it picks well. With thousands of tools, that breaks. They do not fit in its memory, it mixes up similar tools, and it gets slow and expensive.

**The idea.** Do not show the AI all the tools. First **search** for the few that fit, then let the AI choose from only those. It works like a librarian: you do not read every book in the library, you ask for the 8 most relevant ones.

**What it does.** You type "Send an invoice for $50 to bob@example.com". The agent:

1. Breaks it into steps: create the invoice, then send it.
2. Searches 3,666 tools and keeps the best 8 for each step.
3. Lets the AI pick one tool and fill in the details.
4. Checks the details are valid before calling anything.
5. Asks **you** before anything that moves money or deletes data.
6. Calls the real PayPal sandbox and answers with the real invoice id.

**Why it matters.** The AI always sees 8 tools, whether there are 50 or 5,000. So adding more APIs does not make it slower or worse.

## Where the 3,666 tools come from

**3,666 = 132 given in the task + 3,531 added by me + 3 built in.**

| Source | Tools | Given or added | Where calls go | Link |
|---|---|---|---|---|
| PayPal Postman collection | 132 | **Given in the task** | Real PayPal sandbox | [Postman](https://www.postman.com/paypal/paypal-public-api-workspace/collection/ujhlb45/paypal-apis) |
| PayPal OpenAPI specs | 0 new, adds argument schemas to the 132 | Added | Real PayPal sandbox | [GitHub](https://github.com/paypal/paypal-rest-api-specifications) |
| Stripe OpenAPI | 612 | Added | Simulated server | [GitHub](https://github.com/stripe/openapi) |
| GitHub REST OpenAPI | 1,307 | Added | Simulated server | [GitHub](https://github.com/github/rest-api-description) |
| Twilio OpenAPI | 1,438 | Added | Simulated server | [GitHub](https://github.com/twilio/twilio-oai) |
| Slack Web API OpenAPI | 174 | Added | Simulated server | [GitHub](https://github.com/slackapi/slack-api-specs) |
| `rag_search`, `system_search`, `compute` | 3 | Built in | Local | [code](apps/api/toolscale/internal_tools/handlers.py) |

1. **Given.** Every request in the PayPal collection became one tool.
2. **Added.** The task says "imagine scaling this from 50 PayPal APIs to 500 APIs from various services". I did not imagine it. I added 4 real API specs and measured it.
3. **Simulated server.** Stripe, GitHub, Twilio and Slack calls go to one server that answers from each spec's response schemas. So all 3,666 tools can run in the demo without real accounts.
4. **No tool is hand written.** A Postman parser and an OpenAPI parser generate all of them ([code](apps/api/toolscale/registry)). Adding a service is one line in [specs/sources.yaml](specs/sources.yaml).

In the app, click **3,666 tools** in the top bar, or open the Tools page, to see this breakdown with links.

![Where the tools come from](docs/screenshots/tools.png)

## How a request is answered

```mermaid
flowchart TD
  Q[Your request] --> P[1. Plan: split into steps]
  P --> R[2. Search: best 8 of 3,666 tools per step]
  R --> S[3. Pick: AI chooses one tool and fills arguments]
  S --> V[4. Check: arguments match the schema?]
  V -->|no| S
  V --> C{5. Moves money or deletes?}
  C -->|yes| H[Ask you to approve]
  C -->|no| X[6. Call the API]
  H -->|approved| X
  H -->|rejected| A
  X -->|API error| E[7. Fix the call from the error]
  E --> S
  X --> A[8. Answer with real ids and amounts]
```

| Step | In plain words | Technically | Code |
|---|---|---|---|
| 1. Plan | Break the request into small steps | Strong model returns a step list with dependencies, resolves dates like "last month" | [graph.py](apps/api/toolscale/agent/graph.py) |
| 2. Search | Find the 8 tools that fit each step | BM25 + vector search, merged with Reciprocal Rank Fusion, service boost, cross encoder rerank | [index.py](apps/api/toolscale/retrieval/index.py) |
| 3. Pick | AI chooses one and fills in details | Model sees only 8 JSON schemas plus earlier step results | [graph.py](apps/api/toolscale/agent/graph.py) |
| 4. Check | Make sure nothing is missing or wrong | JSON Schema validation, errors go back to the model, max 2 repairs | [validate.py](apps/api/toolscale/agent/validate.py) |
| 5. Approve | Ask you before money moves | Tools tagged read, write, money, destructive at ingest. LangGraph `interrupt()` pauses the run | [side_effects.py](apps/api/toolscale/registry/side_effects.py) |
| 6. Call | Run the API | One generic HTTP executor: OAuth, idempotency keys, retries, circuit breaker. Independent steps run in parallel | [executor.py](apps/api/toolscale/execution/executor.py) |
| 7. Fix | If the API says no, try to correct it | The API's own error goes back to the model. Changed money amounts need approval again | [graph.py](apps/api/toolscale/agent/graph.py) |
| 8. Answer | Tell you what happened | Fast model writes from real results, never says a failed step worked | [prompts.py](apps/api/toolscale/agent/prompts.py) |

The two tools the task asked for are ordinary tools in the same list, so the agent can mix them with API calls:

| Tool | In plain words | Example |
|---|---|---|
| `rag_search` | Answers questions from PayPal's docs, with sources | "How do PayPal refunds work?" |
| `system_search` | Answers questions about the system itself | "What tools are available for invoices?", "What's the status of my last request?" |

![Approval card](docs/screenshots/approval.png)

## ScreenShots

![Screenshot1](./docs/screenshots/Screenshot%20From%202026-12-19%2021-47-46.png) | ![Screenshot2](./docs/screenshots/Screenshot%20From%202026-12-19%2021-47-56.png) | ![Screenshot3](./docs/screenshots/Screenshot%20From%202026-12-19%2021-50-24.png) | ![Screenshot4](./docs/screenshots/Screenshot%20From%202026-12-19%2021-58-47.png)

## Does it hold up at scale?

I tested the search on **85 hand labelled requests**, each with one correct tool. Then I ran them against registries from 53 to 3,649 tools. The score is **Recall@8**: how often the correct tool is in the 8 the AI sees.

| Tools in registry | Keyword search only | Full router |
|---|---|---|
| 53 | 0.86 | 0.88 |
| 118 | 0.90 | 0.92 |
| 503 | 0.92 | 0.90 |
| 2,003 | 0.80 | 0.85 |
| 3,649 | 0.72 | 0.82 |

**In plain words:** simple keyword search gets lost as tools grow. The full router still finds the right tool 82% of the time at 3,649 tools, in about 12 ms.

1. Every money and destructive action asked for approval: 28 labelled tools, 0 misses, 0 false alarms.
2. These numbers are before fine tuning the search models.
3. The run used 3,649 tools, before 17 collection only calls were added.
4. Charts and all numbers: [Benchmark page](https://toolscale-web.onrender.com/eval/) and [eval/results/latest_report.md](eval/results/latest_report.md).

## Try it

1. Open the [live demo](https://toolscale-web.onrender.com) and press **Continue without login**.
2. Click an example question. The first row has the three questions from the task.
3. Watch the **Live trace** on the right: the plan, the 8 tools found with scores, the tool picked, each API call.
4. When an approval card shows, press **Approve** or **Reject**.
5. Open the Langfuse or LangSmith link under the answer to see the full trace.

Good questions to try:

| Ask | What it shows |
|---|---|
| Send an invoice for $50 to bob@example.com for web design | 2 steps and an approval |
| What was my total sales volume last month? | Date handling and a calculation |
| Is there a dispute open from user_123? | A simple real PayPal lookup |
| Refund a captured payment in full, then press Reject | Nothing happens without your yes |
| How do PayPal refunds work and how long do I have? | The RAG tool with citations |
| Create a GitHub issue in acme/api titled Login bug and post Issue created to the Slack channel general | Two services in one request |

## Tech stack

| Part | What it does here | Why this one |
|---|---|---|
| LangGraph | Runs the steps: plan, pick, approve, call, answer | Saved state and `interrupt()` for approvals, so you can approve minutes later |
| FastAPI | Backend, streams progress live (SSE) | Async and simple streaming |
| Next.js + Tailwind | The chat, live trace, Tools and Benchmark pages | Builds to a static site for free hosting |
| Groq | Main AI (gpt-oss 120B to plan and pick, gpt-oss 20B to answer) | Free and fast |
| AI Credits | Backup AI when Groq hits a rate limit | OpenAI compatible |
| Own OpenAI compatible client | One small client for Groq, AI Credits and Ollama, with fallback | LiteLLM used 130 MB, too much for a 512 MB free server |
| BM25 + Pinecone | Keyword search + vector search over tools | Exact API words plus meaning |
| bge small + MiniLM | Search and rerank models, can be fine tuned and run as ONNX on CPU | Small enough for a free server |
| PostgreSQL | Users, chats, runs, approvals, saved agent state | Survives restarts |
| Redis | Login tokens, search cache, rate limits | Fast, with a guard for the free 30 MB |
| Langfuse + LangSmith | Records every step for review | Public trace links per answer |
| Render + GitHub Actions | Hosting, plus a ping that keeps it awake | Free |

## Run it yourself

```bash
git clone https://github.com/amareshhebbar/toolscale-agent
cd toolscale-agent
cp .env.example .env
docker compose up
```

Open http://localhost:3000. Without keys it runs on the built in PayPal mock. Full setup, tests and deploy: [docs/IMPLEMENTATION.md](docs/IMPLEMENTATION.md).

## Where each task requirement is answered

| Requirement | Where |
|---|---|
| Agent structure | [DESIGN.md section 4](docs/DESIGN.md#4-agent-structure) |
| Tool selection and routing | [DESIGN.md section 5](docs/DESIGN.md#5-tool-selection-and-routing) |
| State management | [DESIGN.md section 6](docs/DESIGN.md#6-state-management) |
| Scalability | [DESIGN.md section 7](docs/DESIGN.md#7-scalability) |
| Error handling | [DESIGN.md section 8](docs/DESIGN.md#8-error-handling) |
| RAG Pipeline Tool and System Search Tool | [DESIGN.md section 9](docs/DESIGN.md#9-the-two-required-tools) |
| Framework choice and trade offs | [DESIGN.md section 12](docs/DESIGN.md#12-framework-choices-and-trade-offs) |
| Working code and how to run it | [IMPLEMENTATION.md](docs/IMPLEMENTATION.md) |

## Repository

```
apps/api      backend: agent, tool registry, search, executor, simulated server, eval
apps/web      Next.js frontend
specs         PayPal Postman collection, PayPal specs, source list
kb            documents for the RAG tool
eval          benchmark questions and results
router        fine tuning of the search models
docs          design document, setup guide, screenshots
```
