source: https://developer.paypal.com/docs/api/payments_payment_v2
# Payments
Call the Payments API to authorize payments, capture authorized payments, refund payments that have already been captured, and show payment information. Use the Payments API in conjunction with the Orders API . For more information, see the PayPal Checkout Overview .

## Show details for authorized payment
GET /v2/payments/authorizations/{authorization_id}
Shows details for an authorized payment, by ID.
Required parameters: authorization_id
Responses: 200: A successful request returns the HTTP 200 OK status code and a JSON response body that shows authorization details.

## Capture authorized payment
POST /v2/payments/authorizations/{authorization_id}/capture
Captures an authorized payment, by ID.
Required parameters: authorization_id
Responses: 200: A successful request returns the HTTP 200 OK status code and a JSON response body that shows captured payment details. ; 201: A successful request returns the HTTP 201 Created status code and a JSON response body that shows captured payment details. ; 400: The request failed because it is not well-formed or is syntactically incorrect or violates schema. ; 409: The server has detected a conflict while processing this request. ; 422: The request failed because it is semantically incorrect or failed business validation.

## Reauthorize authorized payment
POST /v2/payments/authorizations/{authorization_id}/reauthorize
Reauthorizes an authorized PayPal account payment, by ID. To ensure that funds are still available, reauthorize a payment after its initial three-day honor period expires. Within the 29-day authorization period, you can issue multiple re-authorizations after the honor period expires. If 30 days have transpired since the date of the original authorization, you must create an authorized payment instead of reauthorizing the original authorized payment. A reauthorized payment itself has a new honor period of three days. You can reauthorize an authorized payment from 4 to 29 days after the 3-day honor period. The allowed amount depends on context and geography, for example in US it is up to 115% of the original authorized amount, not to exceed an increase of $75 USD. Supports only the `amount` request parameter.
Required parameters: authorization_id
Responses: 200: A successful request returns the HTTP 200 OK status code and a JSON response body that shows the reauthorized payment details. ; 201: A successful request returns the HTTP 201 Created status code and a JSON response body that shows the reauthorized payment details. ; 400: The request failed because it is not well-formed or is syntactically incorrect or violates schema. ; 422: The request failed because it either is semantically incorrect or failed business validation.

## Void authorized payment
POST /v2/payments/authorizations/{authorization_id}/void
Voids, or cancels, an authorized payment, by ID. You cannot void an authorized payment that has been fully captured.
Required parameters: authorization_id
Responses: 200: A successful request returns the HTTP 200 OK status code and a JSON response body that shows authorization details. This response is returned when the Prefer header is set to return=representation. ; 409: The request failed because a previous call for the given resource is in progress. ; 422: The request failed because it either is semantically incorrect or failed business validation.

## Show captured payment details
GET /v2/payments/captures/{capture_id}
Shows details for a captured payment, by ID.
Required parameters: capture_id
Responses: 200: A successful request returns the HTTP 200 OK status code and a JSON response body that shows captured payment details.

## Refund captured payment
POST /v2/payments/captures/{capture_id}/refund
Refunds a captured payment, by ID. For a full refund, include an empty payload in the JSON request body. For a partial refund, include an amount object in the JSON request body.
Required parameters: capture_id
Responses: 200: A successful request returns the HTTP 200 OK status code and a JSON response body that shows refund details. ; 201: A successful request returns the HTTP 201 Created status code and a JSON response body that shows refund details. ; 400: The request failed because it is not well-formed or is syntactically incorrect or violates schema. ; 409: The request failed because a previous call for the given resource is in progress. ; 422: The request failed because it either is semantically incorrect or failed business validation.

## Find a list of eligible payment methods.
POST /v2/payments/find-eligible-methods
Get a list of eligible payment methods based on the input parameters provided.
Responses: 200: A successful request returns the HTTP 200 OK status code and a JSON response body that provides list of eligibile payments. ; 400: The request failed because it is not well-formed or is syntactically incorrect or violates schema. ; 422: The request failed because it either is semantically incorrect or failed business validation.

## Show refund details
GET /v2/payments/refunds/{refund_id}
Shows details for a refund, by ID.
Required parameters: refund_id
Responses: 200: A successful request returns the HTTP 200 OK status code and a JSON response body that shows refund details.
