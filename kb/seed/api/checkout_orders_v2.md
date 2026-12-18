source: https://developer.paypal.com/docs/api/checkout_orders_v2
# Orders
An order represents a payment between two or more parties. Use the Orders API to create, update, retrieve, authorize, and capture orders.

## Create order
POST /v2/checkout/orders
Creates an order. Merchants and partners can add Level 2 and 3 data to payments to reduce risk and payment processing costs. For more information about processing payments, see checkout or multiparty checkout . Note: For error handling and troubleshooting, see Orders v2 errors .
Responses: 200: A successful response to an idempotent request returns the HTTP `200 OK` status code with a JSON response body that shows order details. ; 201: A successful request returns the HTTP `201 Created` status code and a JSON response body that includes by default a minimal response with the ID, status, and HATEOAS links. If you require the complete ; 202: The request has been accepted for processing, but the processing has not been completed yet. The server returns the HTTP `202 Accepted` status code to indicate that the request is valid and will be ha ; 400: Request is not well-formed, syntactically incorrect, or violates schema. ; 422: The requested action could not be performed, semantically incorrect, or failed business validation.

## Show order details
GET /v2/checkout/orders/{id}
Shows details for an order, by ID. Note: For error handling and troubleshooting, see Orders v2 errors .
Required parameters: id
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows order details.

## Update order
PATCH /v2/checkout/orders/{id}
Updates an order with a `CREATED` or `APPROVED` status. You cannot update an order with the `COMPLETED` status. To make an update, you must provide a `reference_id`. If you omit this value with an order that contains only one purchase unit, PayPal sets the value to `default` which enables you to use the path: \"/purchase_units/@reference_id=='default'/{attribute-or-object}\" . Merchants and partners can add Level 2 and 3 data to payments to reduce risk and payment processing costs. For more information about processing payments, see checkout or multiparty checkout . Note: For error handling and troubleshooting, see Orders v2 errors . Patchable attributes or objects: Attribute Op Notes intent replace payer replace, add Using replace op for payer will replace the whole payer object with the value sent in request. purchase_units replace, add purchase_units[].custom_id replace, add, remove purchase_units[].description replace, add, remove purchase_units[].payee.email replace purchase_units[].shipping.name replace, add purchase_units[].shipping.email_address replace, add purchase_units[].shipping.phone_number replace, add purchase_units[].shipping.options replace, add purchase_units[].shipping.address replace, add purchase_units[].shipping.type replace, add purchase_units[].soft_descriptor replace, remove purchase_units[].amount replace purchase_units[].items replace, add, remove purchase_units[].invoice_id replace, add, remove purchase_units[].payment_instruction replace purchase_units[].payment_instruction.disbursement_mode replace By default, disbursement_mode is INSTANT . purchase_units[].payment_instruction.payee_receivable_fx_rate_id replace, add, remove purchase_units[].payment_instruction.platform_fees replace, add, remove purchase_units[].supplementary_data.airline replace, add, remove purchase_units[].supplementary_data.card replace, add, remove application_context.client_configuration replace, add
Required parameters: id
Responses: 400: Request is not well-formed, syntactically incorrect, or violates schema. ; 422: The requested action could not be performed, semantically incorrect, or failed business validation.

## Confirm the Order
POST /v2/checkout/orders/{id}/confirm-payment-source
Payer confirms their intent to pay for the the Order with the given payment source.
Required parameters: id
Responses: 200: A successful request indicates that the payment source was added to the Order. A successful request returns the HTTP `200 OK` status code with a JSON response body that shows order details. ; 400: Request is not well-formed, syntactically incorrect, or violates schema. ; 422: The requested action could not be performed, semantically incorrect, or failed business validation.

## Authorize payment for order
POST /v2/checkout/orders/{id}/authorize
Authorizes payment for an order. To successfully authorize payment for an order, the buyer must first approve the order or a valid payment_source must be provided in the request. A buyer can approve the order upon being redirected to the rel:approve URL that was returned in the HATEOAS links in the create order response. Note: For error handling and troubleshooting, see Orders v2 errors .
Required parameters: id
Responses: 200: A successful response to an idempotent request returns the HTTP `200 OK` status code with a JSON response body that shows authorized payment details. ; 201: A successful response to a non-idempotent request returns the HTTP `201 Created` status code with a JSON response body that shows authorized payment details. If a duplicate response is retried, return ; 202: The request has been accepted for processing, but the processing has not been completed yet. The server returns the HTTP `202 Accepted` status code to indicate that the request is valid and will be ha ; 207: The request was successfully processed, but the result contains mixed outcomes. When an order includes multiple purchase units, the server returns the HTTP `207 Multi-Status` code to indicate that one ; 400: Request is not well-formed, syntactically incorrect, or violates schema. ; 409: The request could not be completed due to a conflict with the current state of the resource. The HTTP `409 Conflict` status code is returned when the requested operation is not allowed because the ord

## Capture payment for order
POST /v2/checkout/orders/{id}/capture
Captures payment for an order. To successfully capture payment for an order, the buyer must first approve the order or a valid payment_source must be provided in the request. A buyer can approve the order upon being redirected to the rel:approve URL that was returned in the HATEOAS links in the create order response. Note: For error handling and troubleshooting, see Orders v2 errors .
Required parameters: id
Responses: 200: A successful response to an idempotent request returns the HTTP `200 OK` status code with a JSON response body that shows captured payment details. ; 201: A successful response to a non-idempotent request returns the HTTP `201 Created` status code with a JSON response body that shows captured payment details. If a duplicate response is retried, returns  ; 202: The request has been accepted for processing, but the processing has not been completed yet. The server returns the HTTP `202 Accepted` status code to indicate that the request is valid and will be ha ; 207: The request was successfully processed, but the result contains mixed outcomes. When an order includes multiple purchase units, the server returns the HTTP `207 Multi-Status` code to indicate that one ; 400: Request is not well-formed, syntactically incorrect, or violates schema. ; 409: The request could not be completed due to a conflict with the current state of the resource. The HTTP `409 Conflict` status code is returned when the requested operation is not allowed because the ord

## Add tracking information for an Order.
POST /v2/checkout/orders/{id}/track
Adds tracking information for an Order.
Required parameters: id
Responses: 200: A successful response to an idempotent request returns the HTTP `200 OK` status code with a JSON response body that shows tracker details. ; 201: A successful response to a non-idempotent request returns the HTTP `201 Created` status code with a JSON response body that shows tracker details. If a duplicate response is retried, returns the HTTP  ; 400: Request is not well-formed, syntactically incorrect, or violates schema. ; 422: The requested action could not be performed, semantically incorrect, or failed business validation.

## Update or cancel tracking information for an order
PATCH /v2/checkout/orders/{id}/trackers/{tracker_id}
Updates or cancels the tracking information for a PayPal order, by ID. Updatable attributes or objects: Attribute Op Notes items replace Using replace op for items will replace the entire items object with the value sent in request. notify_payer replace, add status replace Only patching status to CANCELLED is currently supported.
Required parameters: id, tracker_id
Responses: 400: Request is not well-formed, syntactically incorrect, or violates schema. ; 422: The requested action could not be performed, semantically incorrect, or failed business validation.

## Receive updated order information via callback URL
POST /v2/checkout/orders/order-update-callback
The documentation for this 'endpoint' is different from the other endpoints under v2 Orders. For this endpoint the role of client and server is reversed. The client sending the request is PayPal, and the server sending the response is the merchant. In the request, PayPal will send the buyer's redacted shipping address and selected shipping option to the callback URL defined the create order request. The response from the merchant will update the Orders resource.
Responses: 200: The callback to merchant was successful. ; 400: The request is not well-formed, is syntactically incorrect, or violates the schema. ; 422: The requested action could not be completed, was semantically incorrect, or failed business validation.
