# Design: a scalable agentic system for thousands of tools

## 1. The problem

LLM tool use gets worse as tools are added. With 5 tools the model picks well. With 100 it starts to confuse similar tools. With 1,000 the schemas no longer fit in the context window, and even when they fit, the model picks the wrong tool, invents parameters, or stops early. Cost and latency also grow with every tool in the prompt.

So the number of tools cannot be a prompt size problem. It has to be a search problem.

## 2. The core idea

1. **Never put the whole catalog in the prompt.** Treat tools as documents. For each step, retrieve a small candidate set (k = 8) and show only those schemas.
2. **Split the request into steps first.** A planner turns "send an invoice for $50 to bob" into "create a draft invoice" and "send the invoice from step 1". A short, specific step goal is a much better search query than the raw message.
3. **Make every tool generic.** Tools are data (`ToolSpec`) generated from Postman and OpenAPI. One executor runs all of them. Adding 1,000 tools is an ingest, not a code change.
4. **Guard the edges.** Validate arguments against the JSON schema before any call. Feed real API errors back for repair. Ask the human before anything that moves money or destroys data.

The result: the prompt size depends on k, not on the catalog size.

## 3. Architecture

```mermaid
flowchart LR
  subgraph Offline
    S[Postman + OpenAPI specs] --> P[Parsers]
    P --> R[(Tool registry: Postgres)]
    P --> Q[Synthetic queries per tool]
    Q --> C[Tool cards]
    C --> V[(Vector store: Chroma or Pinecone)]
    C --> B[BM25 index]
    Q --> T[Router fine tuning]
    T --> M[ONNX retriever + reranker]
  end
  subgraph Online
    U[User] --> W[Next.js]
    W -->|SSE| A[FastAPI]
    A --> G[LangGraph agent]
    G --> RT[Retrieval router]
    RT --> V
    RT --> B
    RT --> M
    G --> X[Generic executor]
    X --> PP[PayPal sandbox or mock]
    X --> O[Other services]
    X --> I[Internal tools: rag_search, system_search, compute]
    G --> CP[(Checkpoints: Postgres)]
    G --> LF[Langfuse / LangSmith]
  end
```

## 4. Agent structure

One LangGraph state graph with six nodes:

```mermaid
flowchart TD
  start --> plan
  plan -->|reply or clarify| respond
  plan --> select
  select -->|clarify| respond
  select --> confirm
  confirm --> execute
  execute -->|steps left or repair| select
  execute --> respond
```

| Node | Model | Job |
|---|---|---|
| plan | strong | Turns the conversation into steps with dependencies. Resolves relative dates. Sees only services and tool group names (the hierarchy), never individual tools. Can reply directly or ask a clarifying question |
| select | strong | For every ready step, in parallel: retrieve 8 candidates, then pick one tool and fill its arguments using full schemas and earlier results. Validates with jsonschema and repairs up to 2 times. Can ask for a new search (`{"search": ...}`) if no candidate fits |
| confirm | none | If a selected tool is `money` or `destructive`, pauses with `interrupt()` and shows the exact call. Resumes with approve or reject |
| execute | none | Runs selected steps in parallel. External calls first, then `compute` steps that aggregate their results |
| respond | fast | Writes the answer from step outcomes. Never claims a failed or cancelled step worked |

**Why one graph and not a crew of agents.** A supervisor with specialist agents (invoices agent, disputes agent) is the usual answer, but it moves the scaling problem into agent selection, multiplies LLM calls, and makes behavior harder to test. Here the "specialist" is the retrieved tool set itself: the step for disputes only ever sees dispute tools. Every path through the graph is deterministic code around two LLM calls per step, which is why the full agent can be tested end to end with a scripted LLM.

**Why plan first.** The planner does the decomposition and the date math once, with the conversation in view. Selection then works on short, precise goals, which retrieve far better than chatty user messages. Dependencies let independent steps run in parallel.

## 5. Tool selection and routing

Each tool becomes a **tool card**: service, group, summary, method and path, short description, parameter names, and 8 synthetic user queries. The synthetic queries matter most: users say "bill bob 50 dollars", not "create draft invoice".

Retrieval for one step:

| Stage | Method | Output |
|---|---|---|
| 1. Lexical recall | BM25 over cards with a light stemmer and camelCase splitting | top 50 |
| 2. Dense recall | Embedding search (fine tuned bge small in production) | top 50 |
| 3. Service aware boost | If the planner or the query names a service, the same two searches run again filtered to that service and are added to the fusion. A boost, never a hard filter, so a wrong hint cannot hide the right tool | extra lists |
| 4. Fusion | Reciprocal Rank Fusion | about 60 |
| 5. Rerank | Cross encoder (fine tuned MiniLM in production) on the top 30 | top 8 |
| 6. Always on | `rag_search`, `system_search`, `compute` are appended | 11 |
| 7. Escape hatch | The selector can return `{"search": "..."}` and get a fresh candidate set once | |

**Why retrieval and not a classifier.** A classifier over tool ids must be retrained for every new tool and fails on tools it never saw. A bi encoder ranks any new tool card with no retraining. The training script holds out an entire service (Twilio) to prove this generalization.

**Why BM25 and dense together.** API names are full of exact tokens (`refund`, `dispute`, `payout`, `webhook`) that embeddings blur, while users paraphrase in ways BM25 misses. The benchmark shows each alone dropping faster than the fusion as the catalog grows.

**Caching.** The retrieval result for a normalized step goal is cached (Redis in production), so repeated phrasings skip search entirely.

## 6. State management

| State | Where | Why |
|---|---|---|
| Conversation, plan, step results, pending interrupt | LangGraph checkpointer (Postgres in production, SQLite locally) keyed by `user_id:thread_id` | Survives restarts. An approval can arrive minutes later, or on another API instance |
| Users, threads, runs, tool calls, confirmations | Postgres tables | Audit log, run history, and the data behind `system_search` |
| Tool registry | Postgres `tools` table plus an in memory index | Fast lookups. The registry is the source of truth for the vector store |
| Token cache, retrieval cache, rate limit counters | Redis | Shared across instances |

Per turn, the graph resets `plan` and `results` but keeps `messages`, so follow ups like "send it" work. A new message on a thread with a pending approval expires that approval.

## 7. Scalability

1. **Prompt size is constant.** It depends on k = 8 tools, not on 50 or 5,000.
2. **Adding a service is configuration.** One entry in `specs/sources.yaml`, then `toolscale ingest`. The executor, mock and UI pick it up.
3. **Retrieval cost grows slowly.** At 3,649 tools a full hybrid search with rerank takes about 12 ms at p50 on two CPU cores. A vector database with metadata filters handles hundreds of thousands of tools the same way.
4. **The API is stateless.** All state lives in Postgres and Redis, so API instances scale horizontally.
5. **LLM calls per request are bounded.** One plan call, one select call per step (plus at most 2 repairs), one answer call. Steps run in parallel.
6. **Providers can fail over.** A small OpenAI compatible client talks to Groq, AI Credits, OpenRouter, Cerebras and Ollama. On a rate limit the next model in `LLM_FALLBACKS` is used.

## 8. Error handling

| Failure | What happens |
|---|---|
| Arguments do not match the schema | jsonschema errors go back to the selector, up to 2 repairs, before any HTTP call |
| Selector picks a tool that is not a candidate | Treated as a validation error |
| No candidate fits | Selector asks for a new search once, then asks the user |
| Missing information | Planner or selector returns one clarifying question instead of guessing |
| HTTP 400, 404, 409, 422 | The API's own error (PayPal `name` and `details[].issue`) goes back for repair. Changed arguments on a money action need approval again |
| HTTP 401 | OAuth token refreshed once, then retried |
| HTTP 429 and 5xx, timeouts | Exponential backoff with jitter. POSTs are retried only when they carry a `PayPal-Request-Id`, so a retry can never double charge |
| A service keeps failing | Circuit breaker opens for 30 seconds and the user is told |
| A step fails | Steps that depend on it are skipped, and the answer says so |
| LLM provider error | Fallback chain. If all fail, the run is marked failed and the error is streamed |
| Loops | Hard limits on steps (6), repairs (2) and graph loops (12) |

## 9. The two required tools

**RAG Pipeline Tool (`rag_search`).** Markdown sources (a hand written PayPal guide, docs generated from the OpenAPI descriptions, and optionally the crawled developer docs) are split by headings into 2,800 character chunks with overlap. Search is BM25 plus dense with RRF and rerank, top 5. The fast model answers only from those chunks with numbered citations, and says it does not know when nothing relevant is found.

**System Search Tool (`system_search`).** Three modes. `capabilities` searches the tool registry with the same router and groups results by service and group ("what tools are available for managing invoices"). `requests` reads the current user's runs and tool calls ("what is the status of my last request"). `pending` lists approvals waiting for the user. It never runs free form SQL from the LLM.

Both are ordinary `ToolSpec` entries, executed by the same executor, so the planner can mix them with API steps.

## 10. Safety

Every tool gets a side effect level at ingest: `read`, `write`, `money` or `destructive`, from rules on method, path and name plus a small overrides file. `money` and `destructive` need approval by default (`CONFIRM_LEVELS`). The approval card shows the exact method, path and arguments. Users can only see and approve their own runs. Requests are rate limited per user.

## 11. Observability

Every graph node, LLM call and tool call is wrapped with a tracing decorator. With Langfuse keys set, traces go to Langfuse (cloud or the bundled local stack). With LangSmith keys set, they go to LangSmith. The trace link is streamed to the UI. Independently, every run and tool call is stored in Postgres, and the UI shows a live trace for each request: plan, retrieved candidates with scores, chosen tool and arguments, HTTP status and latency, repairs and approvals.

## 12. Framework choices and trade offs

| Option | Strengths | Weaknesses | Decision |
|---|---|---|---|
| **LangGraph** | Explicit state graph, durable checkpoints, `interrupt()` for human approval, streaming of custom events, Postgres saver | More code than a prebuilt agent. LangChain ecosystem churn | **Chosen.** Human approval and resumable state are hard requirements here |
| LangChain AgentExecutor or ReAct | Fastest to start | Hidden loop, all tools bound up front, hard to add retrieval per step or approvals | Rejected |
| LlamaIndex | Strong RAG, has an object index for tool retrieval | Agent control flow is less explicit, weaker human in the loop story | Ideas reused for RAG only |
| CrewAI | Simple multi agent roles | Agents talking to agents costs tokens and adds nondeterminism. Does not solve tool overload | Rejected |
| DSPy | Optimizes prompts against a metric | Not an orchestration runtime | Good future fit to tune the selector prompt on the eval set |
| From scratch | Full control, no dependency | Would rebuild checkpoints, interrupts and streaming | Rejected. The custom parts (router, executor, registry) are where the value is |

Other choices:

| Choice | Why | Trade off |
|---|---|---|
| Own OpenAI compatible client over LiteLLM | All providers speak the same chat completions API. LiteLLM added about 130 MB of memory, which crashed the 512 MB free server | Provider quirks are handled by hand |
| JSON outputs instead of native function calling | Works the same on every provider, including small Ollama models | Slightly more parsing code (handled, with one retry) |
| Chroma locally, Pinecone on Render | Chroma needs nothing in Docker. Pinecone is hosted, so Render needs no disk | Two adapters behind one interface |
| Fine tuned small models in ONNX int8 | Accurate on this domain, runs on CPU in a 512 MB instance | Needs a GPU once to train (free Kaggle) |
| Own schema driven mock over Prism | Prism runs one spec per process. Twilio alone has 55 spec files. One mock serves all 3,649 operations and keeps PayPal stateful | Long tail responses are synthesized from schemas, not real data |
| FastAPI with SSE over WebSockets | Simple, works through proxies and on Render | One direction only, which is all a chat stream needs |

## 13. Evaluation

The benchmark (see README) measures tool selection at 53, 118, 503, 2,003 and 3,649 tools on 85 hand labelled queries, for five strategies. It also measures the safety gate, an "all tools in the prompt" LLM baseline, and the full agent on 14 scenarios checked against the mock's state.

Offline baseline (hash embedder, lexical reranker): Recall@8 is 0.92 at 118 tools and 0.82 at 3,649 tools for the full strategy, while BM25 alone falls to 0.72. Top 1 is lower (about 0.5 to 0.7), which is expected and fine: the LLM sees the 8 candidates with full schemas and the step goal and makes the final pick. The fine tuned retriever and reranker are trained to lift exactly these numbers, and the notebook reruns the benchmark after training.

## 14. Limits and future work

1. The offline numbers use a hashing embedder so the project runs with zero downloads. Real accuracy comes from the fine tuned ONNX models.
2. Synthetic queries from templates are weak. `toolscale synth` generates LLM written queries and they are cached, which is the single biggest retrieval improvement.
3. The PayPal mock lets an order be captured without a buyer approval step. The sandbox enforces it.
4. Some Slack operations have empty summaries in the spec. Better card text (or LLM written summaries at ingest) would help.
5. Per tenant connected accounts: in a real product, only services a user has connected should be searchable. The store already supports service filters, so this is a small change.
6. Webhook ingestion, so the System Search tool can answer "did the customer pay" from events instead of polling.
7. Tune the selector prompt with DSPy against the eval set, and add a small fine tuned selector model to cut the strong model calls.

## 15. Deployment

| Piece | Where | Why |
|---|---|---|
| API with the embedded mock | One Render free web service (Docker) | Render gives 750 free hours a month, enough for one always awake service. The Stripe, GitHub, Twilio and Slack mock runs in the same process through an in memory transport, so no second service is needed |
| Web app | Render static site (Next.js static export) | Static sites are free and never sleep |
| PayPal | Real sandbox, `api-m.sandbox.paypal.com` | The task is built on the PayPal APIs |
| Postgres | Render free Postgres (or Supabase, Neon) | Users, runs, approvals and checkpoints |
| Redis, Pinecone, Langfuse, LangSmith | Hosted free tiers | No disk needed on the server |
| Keep awake | GitHub Actions job every 10 minutes | Free services sleep after 15 minutes |

Guests ("Continue without login") get a token with a `guest:` id. Their threads, runs, approvals and LangGraph state live only in memory (an in memory repository and an `InMemorySaver`), so nothing about them is written to the database. Logged in users get the Postgres repository and checkpointer.

On first start the API seeds the sandbox with demo invoices and card captures and stores their ids in Redis. The `/examples` endpoint fills those ids into the example questions, so every example works on a fresh sandbox.
