source: https://developer.paypal.com/docs/api/vault_payment_tokens_v3
# Payment Method Tokens
The Payment Method Tokens API saves payment methods so payers don't have to enter details for future transactions. Payers can check out faster or pay without being present after they agree to save a payment method. The API associates a payment method with a temporary setup token. Pass the setup token to the API to exchange the setup token for a permanent token. The permanent token represents a payment method that's saved to the vault. This token can be used repeatedly for checkout or recurring transactions such as subscriptions.

## Create payment token for a given payment source
POST /v3/vault/payment-tokens
Creates a Payment Token from the given payment source and adds it to the Vault of the associated customer.
Responses: 200: Idempotent response for a successful creation of payment token. ; 201: A successful creation of payment token. ; 400: Request is not well-formed, syntactically incorrect, or violates schema. ; 403: Authorization failed due to insufficient permissions. ; 404: Request contains reference to resources that do not exist. ; 422: The requested action could not be performed, semantically incorrect, or failed business validation.

## List all payment tokens
GET /v3/vault/payment-tokens
Returns all payment tokens for a customer.
Responses: 200: Successful execution. ; 400: Request is not well-formed, syntactically incorrect, or violates schema. ; 403: Authorization failed due to insufficient permissions. ; 500: An internal server error has occurred.

## Retrieve a payment token
GET /v3/vault/payment-tokens/{id}
Returns a readable representation of vaulted payment source associated with the payment token id.
Responses: 200: Successful execution. ; 403: Authorization failed due to insufficient permissions. ; 404: The specified resource does not exist. ; 422: The requested action could not be performed, semantically incorrect, or failed business validation. ; 500: An internal server error has occurred.

## Delete payment token
DELETE /v3/vault/payment-tokens/{id}
Delete the payment token associated with the payment token id.
Responses: 204: The server has successfully executed the method, but there is no entity body to return. ; 400: Request is not well-formed, syntactically incorrect, or violates schema. ; 403: Authorization failed due to insufficient permissions. ; 500: An internal server error has occurred.

## Create a setup token
POST /v3/vault/setup-tokens
Creates a Setup Token from the given payment source and adds it to the Vault of the associated customer.
Responses: 200: Idempotent response for a successful creation of setup token. ; 201: A successful creation of setup token. ; 400: Request is not well-formed, syntactically incorrect, or violates schema. ; 403: Authorization failed due to insufficient permissions. ; 422: The requested action could not be performed, semantically incorrect, or failed business validation. ; 500: An internal server error has occurred.

## Retrieve a setup token
GET /v3/vault/setup-tokens/{id}
Returns a readable representation of temporarily vaulted payment source associated with the setup token id.
Responses: 200: Found requested setup-token, returned a payment method associated with the token. ; 403: Authorization failed due to insufficient permissions. ; 404: The specified resource does not exist. ; 422: The requested action could not be performed, semantically incorrect, or failed business validation. ; 500: An internal server error has occurred.
