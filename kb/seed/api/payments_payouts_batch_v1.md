source: https://developer.paypal.com/docs/api/payments_payouts_batch_v1
# Payouts
Use the Payouts API to make payments to multiple PayPal or Venmo recipients. The Payouts API is a fast, convenient way to send commissions, rebates, rewards, and general disbursements. You can send up to 15,000 payments per call. If you integrated the Payouts API before September 1, 2017, you receive transaction reports through Payouts Reporting . The Payouts API uses the ISO 8601 Internet date and time format .

## Create batch payout
POST /v1/payments/payouts
Creates a batch payout. In the JSON request body, pass a `sender_batch_header` and an `items` array. The `sender_batch_header` defines how to handle the payout. The `items` array defines the payout items. You can make payouts to one or more recipients. Notes: PayPal does not process duplicate payouts. If you specify a sender_batch_id that was used in the last 30 days, the API rejects the request with an error message that shows the duplicate sender_batch_id and includes a HATEOAS link to the original payout with the same sender_batch_id . If you receive an HTTP 5 nn status code, you can safely retry the request with the same sender_batch_id . The Payouts API does not support build notation (BN) codes. In a future Payouts release, you can optionally provide BN codes in the PayPal-Partner-Attribution-Id request header. For information about the PayPal-Partner-Attribution-Id header, see HTTP request headers . To learn about or request a BN code, contact your partner manager or see PayPal Partner Program .
Responses: 201: A successful request returns the HTTP 201 Created status code and a JSON response body that shows the ID for the payout and payout details. To show payout status, use the payout_batch_id value that ap ; 400: Request is not well-formed, syntactically incorrect, or violates schema. ; 403: Authorization failed due to insufficient permissions. ; 500: An internal server error has occurred. ; default: The error response.

## Show payout batch details
GET /v1/payments/payouts/{id}
Shows the latest status of a batch payout. Includes the transaction status and other data for individual payout items.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows batch payout details. ; 404: Resource Not Found. ; 500: An internal server error has occurred. ; default: The error response.

## Show payout item details
GET /v1/payments/payouts-item/{payout_item_id}
Shows details for a payout item, by ID. A payout_item_id helps you identify denied payments. If a payment is denied, you can use the payout_item_id to identify the payment even if it lacks a transaction_id .
Responses: 200: A successful request returns the HTTP 200 OK status code and a JSON response body with a payout_item_details object, which contains data about a payout item including the transaction status. ; 404: Resource Not Found. ; 500: An internal server error has occurred. ; default: The error response.

## Cancel unclaimed payout item
POST /v1/payments/payouts-item/{payout_item_id}/cancel
Cancels an unclaimed payout item, by ID. If no one claims the unclaimed item within 30 days, the API automatically returns the funds to the sender. Use this call to cancel the unclaimed item before the automatic 30-day refund. You can cancel payout items with a transaction_status of UNCLAIMED .
Responses: 200: A successful request returns the HTTP `200 OK` status code with a JSON response body that shows payout item details. ; 400: Request is not well-formed, syntactically incorrect, or violates schema. ; 404: Resource Not Found. ; 500: An internal server error has occurred. ; default: The error response.
