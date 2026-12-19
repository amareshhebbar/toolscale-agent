# ToolScale Agent

A chat agent that can use **3,666 API operations** from plain English, and stays accurate as the number of tools grows.

Built for the Datazoic task "Design a Scalable Agentic System".

## Links

| What | Link |
|---|---|
| Task dataset (PayPal Postman collection) | https://www.postman.com/paypal/paypal-public-api-workspace/collection/ujhlb45/paypal-apis |
| Live demo (no login needed) | https://toolscale-web.onrender.com |
| API health | https://toolscale-api.onrender.com/health |
| API reference (Swagger) | https://toolscale-api.onrender.com/docs |
| Benchmark page | https://toolscale-web.onrender.com/eval/ |
| Sample trace in Langfuse | coming after deploy |
| Sample trace in LangSmith | coming after deploy |
| Design document | [docs/DESIGN.md](docs/DESIGN.md) |
| Implementation guide (setup, test, deploy) | [docs/IMPLEMENTATION.md](docs/IMPLEMENTATION.md) |
| Fine tuned router models | training pending, see [router](router) |
| Demo video | coming soon |

The demo runs on Render's free tier. If nobody used it for a while, the first request can take up to a minute while the server wakes up.

## What it is

A chat agent connected to **3,666 API operations**. You ask in plain English. It finds the right API calls, fills the arguments, asks before it moves money, and answers with the real ids and amounts.

## Dataset: what the task gave and what I added

| Source | Tools | Given or added | Mode | Link |
|---|---|---|---|---|
| PayPal Postman collection | 132 | **Given in the task** | Real PayPal sandbox | [Postman](https://www.postman.com/paypal/paypal-public-api-workspace/collection/ujhlb45/paypal-apis) |
| PayPal official OpenAPI specs | 0 new, gives schemas to the 132 above | Added | Real PayPal sandbox | [GitHub](https://github.com/paypal/paypal-rest-api-specifications) |
| Stripe OpenAPI | 612 | Added | Simulated from the spec | [GitHub](https://github.com/stripe/openapi) |
| GitHub REST OpenAPI | 1,307 | Added | Simulated from the spec | [GitHub](https://github.com/github/rest-api-description) |
| Twilio OpenAPI | 1,438 | Added | Simulated from the spec | [GitHub](https://github.com/twilio/twilio-oai) |
| Slack Web API OpenAPI | 174 | Added | Simulated from the spec | [GitHub](https://github.com/slackapi/slack-api-specs) |
| Built in tools | 3 | Asked for in the task | Local | `rag_search`, `system_search`, `compute` |

**3,666 = 132 given in the task + 3,531 added by me + 3 built in.**

The task gave one dataset: the PayPal Postman collection with 50+ calls. Every request in it became a tool (132 operations). I merged it with PayPal's own OpenAPI specs to get full JSON schemas for the arguments.

The task also asks: "imagine scaling this from 50 PayPal APIs to 500 APIs from various services". So I did not imagine it. I added 3,531 real operations from four public API specs and measured how tool selection holds up at each size (see Results).

No tool is hand written. The [registry code](apps/api/toolscale/registry) generates all of them from [the source list](specs/sources.yaml). The same breakdown is live in the app: click "3,666 tools" in the top bar, or open the Tools page. Each source links to its original file and to the parser code on GitHub.

## The problem

With 5 to 10 tools you put every tool in the prompt and let the LLM choose. With 1,000+ tools that breaks: the schemas do not fit in the context window, the model confuses similar tools, and every call gets slow and expensive.

So the question is: **how does one agent use thousands of tools without getting worse?**

## The idea

**The LLM never sees all the tools.** Tools are treated like documents in a search engine. For every step of a request, a retrieval router finds the 8 tools that matter, and only those 8 schemas go into the prompt. The prompt is the same size at 50 tools or 5,000.

## How a question is answered

```mermaid
flowchart TD
  Q[User question] --> P[1. Plan: split into steps]
  P --> R[2. Retrieve: 8 best tools per step]
  R --> S[3. Select: LLM picks one tool and fills arguments]
  S --> V[4. Validate: check arguments against the schema]
  V -->|invalid| S
  V --> C{5. Moves money or deletes?}
  C -->|yes| H[Ask the user to approve]
  C -->|no| X[6. Execute API calls in parallel]
  H -->|approved| X
  H -->|rejected| A
  X -->|API error| E[7. Repair: fix arguments from the error]
  E --> S
  X --> A[8. Answer with ids, amounts and status]
```

1. **Plan.** The planner turns the question into small steps with dependencies, and resolves dates like "last month". "Send an invoice for $50 to bob" becomes "create a draft invoice" and then "send the invoice from step 1". [code](apps/api/toolscale/agent/graph.py)
2. **Retrieve.** For each step, the router runs BM25 keyword search and vector search, merges them with Reciprocal Rank Fusion, boosts the service the step names, and reranks. The top 8 go forward. [code](apps/api/toolscale/retrieval/index.py)
3. **Select.** The LLM sees only those 8 full schemas plus earlier step results, picks one tool and fills its arguments. If none fits, it asks for a new search or asks the user a question.
4. **Validate.** Arguments are checked against the JSON schema before any HTTP call. Errors go back to the LLM, up to 2 repairs. [code](apps/api/toolscale/agent/validate.py)
5. **Approve.** Each tool is tagged at ingest as read, write, money or destructive. Money and destructive calls pause the graph and show the exact call to the user. [code](apps/api/toolscale/registry/side_effects.py)
6. **Execute.** One generic executor runs any tool from its spec. It handles PayPal OAuth tokens, idempotency keys, retries and a circuit breaker. Independent steps run in parallel. [code](apps/api/toolscale/execution/executor.py)
7. **Repair.** A real API error (for example PayPal's `REFUND_AMOUNT_EXCEEDED`) goes back to the LLM to fix the arguments. If the amount changes, the user is asked again.
8. **Answer.** A fast model writes the reply from the step outcomes and never claims a failed or cancelled step worked.

The two tools the task asked for are ordinary tools in the same registry:

| Tool | What it does |
|---|---|
| `rag_search` | Answers docs questions from PayPal guides and API reference, with citations. [code](apps/api/toolscale/internal_tools/handlers.py) |
| `system_search` | Lists available tools for a topic, the status and history of your requests, and actions waiting for approval |

## Tech stack

| Part | Used for | Why |
|---|---|---|
| LangGraph | The agent graph: plan, select, approve, execute, answer | Explicit control flow, saved state, `interrupt()` for human approval, streaming |
| FastAPI | Backend API with live streaming (SSE) | Async and typed, works well with streaming |
| Next.js + Tailwind | Chat UI, live trace panel, tools explorer, benchmark page | Deploys as a static site on Render's free tier |
| Groq | Main LLM (gpt-oss 120B to plan and select, gpt-oss 20B to answer) | Free and very fast |
| AI Credits | Fallback LLM when Groq rate limits | OpenAI compatible gateway, pay in rupees |
| Ollama | Local LLM for offline development | Runs on the laptop, no keys |
| LiteLLM | One interface for all LLM providers, with fallback | Switching provider is one setting |
| BM25 | Keyword search over tool cards | API names are exact words that embeddings blur |
| Pinecone | Vector search over tool cards in production | Hosted, so the free server needs no disk |
| ChromaDB | Vector search locally in Docker | Zero setup |
| bge small + MiniLM | Retriever and reranker, fine tuned on synthetic queries, run as ONNX on CPU | Accurate on this domain, small enough for a free server |
| PostgreSQL | Users, chats, runs, tool calls, approvals, LangGraph checkpoints | State survives restarts, so an approval can come later |
| Redis | Token cache, retrieval cache, rate limits, demo data | Shared and fast |
| Langfuse and LangSmith | Tracing of every node, LLM call and tool call, with public trace links | Shows exactly what the agent did |
| PayPal sandbox | Real PayPal calls | The task asks for the PayPal APIs |
| Built in mock | Stripe, GitHub, Twilio, Slack responses from their schemas | Every one of the 3,666 tools can run in the demo |
| Render + GitHub Actions | Hosting, and a job that keeps the free server awake | Free |

## Try it

1. Open the live demo and press **Continue without login**. Guest chats are not stored in the database.
2. Click any example question. They are grouped: the three task questions, invoices, payments and refunds, reports, other services, docs questions, system questions, and a safety demo.
3. Watch the **Live trace** panel on the right: the plan, the 8 retrieved tools with scores, the chosen tool and arguments, each HTTP call, repairs and approvals.
4. When an **Approval needed** card shows, press Approve or Reject.
5. At the end of each answer, open the Langfuse or LangSmith trace link.

## Results

Tool selection on 85 hand labelled questions (offline embedder, before router fine tuning). Recall@8 means the right tool was in the 8 shown to the LLM.

| Tools in registry | Keyword only (BM25) | Full router |
|---|---|---|
| 53 | 0.86 | 0.88 |
| 118 | 0.90 | 0.92 |
| 503 | 0.92 | 0.90 |
| 2,003 | 0.80 | 0.85 |
| 3,649 | 0.72 | 0.82 |

This run used 3,649 tools, before 17 calls that exist only in the Postman collection were added. Retrieval takes about 12 ms at that size. Every money and destructive action asks for approval (28 labelled tools, 0 misses). Full report: [eval/results/latest_report.md](eval/results/latest_report.md).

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
apps/api      backend: agent, registry, retrieval, executor, mock, API, eval
apps/web      Next.js frontend
router        fine tuning of the retriever and reranker
eval          benchmark questions and results
kb            knowledge base for the RAG tool
specs         PayPal specs, Postman collection, source list
docs          design document, implementation guide, demo script
```
