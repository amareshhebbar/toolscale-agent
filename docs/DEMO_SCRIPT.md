# Demo video script (7 minutes)

Record at 1080p with OBS. Two windows: browser on the left, terminal or editor on the right. Use the Render URL, or run `make api` and `make web` locally. Press Continue without login and point at the banner: guest chats are not stored in the database. All prompts below are one click in the Examples panel.

## 0:00 to 0:40 The problem
Say: "LLMs get worse at tool use as you add tools. This system works with 3,666 real API operations from PayPal, Stripe, GitHub, Twilio and Slack. The trick is the model never sees them all. Each step retrieves the 8 that matter."
Show: the Tools page. Point at the total count and the service filter.

## 0:40 to 1:30 Tools are generated, not written
Show: `specs/sources.yaml` and the Postman collection file. Run `make ingest` and show the counts it prints.
Say: "Every tool comes from the Postman collection or an OpenAPI spec. Adding a service is one config entry."
Show: search "refund a payment" on the Tools page and the scores.

## 1:30 to 3:00 Task prompt 1: send an invoice
Type: "Send an invoice for $50 to bob@example.com for web design"
Point at the trace panel: the plan has two steps, retrieval shows 8 candidates with scores, the chosen tool and arguments, the HTTP 201.
Show the approval card for the send step. Say: "Sending an invoice asks for money, so it waits for approval."
Click Approve. Show the final answer and the invoice id.

## 3:00 to 3:50 Task prompt 2: sales volume
Type: "What was my total sales volume last month?"
Point at the exact date range the planner computed, the real sandbox transaction search call, and the compute step that sums the T0006 payments. Say: "The model does not do arithmetic. A compute tool does."

## 3:50 to 4:30 Task prompt 3: dispute
Type: "Is there a dispute open from user_123?"
Show the disputes list call and the answer naming dispute PP-D-1001.

## 4:30 to 5:10 Safety and error repair
Click "Refund $5 on captured payment ..." from Payments and refunds and approve it. Then click the Safety demo question and press Reject, and show nothing was refunded.

## 5:10 to 5:50 The two special tools
Type: "How do PayPal refunds work?" Show rag_search with sources.
Type: "What's the status of my last request?" Show system_search reading the run history.
Type: "What tools are available for managing invoices?"

## 5:50 to 6:40 Proof it scales
Open the Eval page. Show the Recall@8 chart across 53 to 3,649 tools and the table view. Say which strategy wins and why BM25 alone drops.
Show `docs/DESIGN.md` framework table briefly.

## 6:40 to 7:00 Close
Show the Langfuse trace of one request (or LangSmith). Show `make test` passing.
Say: "LangGraph for control and approvals, hybrid retrieval with a fine tuned router for scale, one generic executor for every API."
