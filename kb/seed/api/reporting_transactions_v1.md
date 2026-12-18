source: https://developer.paypal.com/docs/api/reporting_transactions_v1
# Transaction Search
Use the Transaction Search API to get the history of transactions for a PayPal account. To use the API on behalf of third parties, you must be part of the PayPal partner network. Reach out to your partner manager for the next steps. To enroll in the partner program, see Partner with PayPal . For more information about the API, see the Transaction Search API Integration Guide . Note: To use the API on behalf of third parties, you must be part of the PayPal partner network. Reach out to your partner manager for the next steps. To enroll in the partner program, see Partner with PayPal .

## List transactions
GET /v1/reporting/transactions
Lists transactions. Specify one or more query parameters to filter the transaction that appear in the response. Notes: If you specify one or more optional query parameters, the ending_balance response field is empty. It takes a maximum of three hours for executed transactions to appear in the list transactions call. This call lists transaction for the previous three years.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that lists transactions .

## List all balances
GET /v1/reporting/balances
List all balances. Specify date time to list balances for that time that appear in the response. Notes: It takes a maximum of three hours for balances to appear in the list balances call. This call lists balances upto the previous three years.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that lists balances . ; 400: The request is not well-formed, is syntactically incorrect, or violates schema. ; 403: Authorization failed due to insufficient permissions. ; 500: An internal server error occurred.
