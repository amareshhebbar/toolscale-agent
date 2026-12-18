source: kb/seed/paypal_guide.md
# PayPal integration guide (ToolScale notes)

## Authentication and sandbox
PayPal REST APIs use OAuth 2.0 client credentials. Exchange the app client ID and secret for an access token at POST /v1/oauth2/token with HTTP Basic auth and grant_type=client_credentials. Tokens last about 9 hours (expires_in is in seconds). Cache the token and refresh it shortly before it expires or after a 401 response. Sandbox base URL is https://api-m.sandbox.paypal.com and live is https://api-m.paypal.com. Sandbox apps and test buyer and seller accounts are created in the Developer Dashboard.

## Idempotency
Send a unique PayPal-Request-Id header on POST calls. If the same request is retried with the same PayPal-Request-Id, PayPal returns the original result instead of creating a duplicate payment, refund, payout or invoice. This makes retries after timeouts safe.

## Invoice lifecycle
An invoice starts as DRAFT after create. Sending moves it to SENT (also shown as UNPAID). Partial payments give PARTIALLY_PAID and full payment gives PAID. Only DRAFT invoices can be deleted. Sent or unpaid invoices can be cancelled, which gives CANCELLED. Reminders can only be sent for sent invoices. To bill someone you create a draft with detail.currency_code, at least one item (name, quantity, unit_amount) and a primary recipient email, then call send.

## Disputes
A buyer opens a dispute as an inquiry. It can escalate to a claim reviewed by PayPal, and a chargeback comes from the card issuer. dispute_state values include REQUIRED_ACTION (seller must respond), REQUIRED_OTHER_PARTY_ACTION, UNDER_PAYPAL_REVIEW, APPEALABLE and RESOLVED. The seller can provide evidence, make an offer, send a message to the buyer, or accept the claim. Accepting the claim refunds the buyer and closes the dispute.

## Refunds
A completed capture can be refunded fully or partially with POST /v2/payments/captures/{capture_id}/refund. Omit the amount for a full refund. The sum of refunds cannot exceed the captured amount, otherwise the API returns 422 UNPROCESSABLE_ENTITY with an issue such as REFUND_AMOUNT_EXCEEDED. Refunds are usually allowed for 180 days after the capture.

## Transaction search and reporting
GET /v1/reporting/transactions needs start_date and end_date in ISO 8601 and the range cannot be longer than 31 days. Newly completed transactions can take up to 3 hours to appear. Each row has transaction_info with transaction_event_code, transaction_amount and transaction_status. Common event codes: T0006 is a checkout payment received, T1107 is a refund sent, T0000 is a general payment sent such as a payout. Sales volume is usually the sum of positive T0006 amounts in the period. GET /v1/reporting/balances returns account balances by currency.

## Payouts
Payouts send money to many recipients in one batch with POST /v1/payments/payouts. The request has sender_batch_header (with a unique sender_batch_id) and items with recipient_type, receiver, amount and note. Batches start as PENDING and move to SUCCESS. Unclaimed payout items can be cancelled.

## Common errors
400 INVALID_REQUEST means the request is not well formed or a required field is missing. 401 means the token is missing or expired. 403 NOT_AUTHORIZED means the app lacks a permission scope. 404 RESOURCE_NOT_FOUND means the id does not exist. 422 UNPROCESSABLE_ENTITY means business validation failed, and details[].issue names the exact rule. 429 RATE_LIMIT_REACHED means slow down and retry with backoff. 5xx errors are transient and safe to retry with the same PayPal-Request-Id.
