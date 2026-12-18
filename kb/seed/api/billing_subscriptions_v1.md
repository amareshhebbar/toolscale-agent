source: https://developer.paypal.com/docs/api/billing_subscriptions_v1
# Subscriptions
You can use billing plans and subscriptions to create subscriptions that process recurring PayPal payments for physical or digital goods, or services. A plan includes pricing and billing cycle information that defines the amount and frequency of charge for a subscription. You can also define a fixed plan, such as a $5 basic plan or a volume- or graduated-based plan with pricing tiers based on the quantity purchased. For more information, see Subscriptions Overview .

## Create plan
POST /v1/billing/plans
Creates a plan that defines pricing and billing cycle details for subscriptions.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows billing plan details. ; 201: A successful request returns the HTTP `201 Created` status code and a JSON response body that shows billing plan details. ; 400: Bad Request. Request is not well-formed, syntactically incorrect, or violates schema. ; 401: Authentication failed due to missing authorization header, or invalid authentication credentials. ; 403: Authorization failed due to insufficient permissions. ; 422: The requested action could not be performed, semantically incorrect, or failed business validation.

## List plans
GET /v1/billing/plans
Lists billing plans.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that lists billing plans. ; 400: Request is not well-formed, syntactically incorrect, or violates schema. ; 401: Authentication failed due to missing authorization header, or invalid authentication credentials. ; 403: Authorization failed due to insufficient permissions. ; 404: The specified resource does not exist. ; 500: An internal server error has occurred.

## Show plan details
GET /v1/billing/plans/{id}
Shows details for a plan, by ID.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows plan details. ; 401: Authentication failed due to missing authorization header, or invalid authentication credentials. ; 403: Authorization failed due to insufficient permissions. ; 404: The specified resource does not exist. ; 500: An internal server error has occurred.

## Update plan
PATCH /v1/billing/plans/{id}
Updates a plan with the `CREATED` or `ACTIVE` status. For an `INACTIVE` plan, you can make only status updates. You can patch these attributes and objects: Attribute or object Operations description replace payment_preferences.auto_bill_outstanding replace taxes.percentage replace payment_preferences.payment_failure_threshold replace payment_preferences.setup_fee replace payment_preferences.setup_fee_failure_action replace name replace
Responses: 204: A successful request returns the HTTP `204 No Content` status code with no JSON response body. ; 400: Request is not well-formed, syntactically incorrect, or violates schema. ; 401: Authentication failed due to missing authorization header, or invalid authentication credentials. ; 403: Authorization failed due to insufficient permissions. ; 404: The specified resource does not exist. ; 422: The requested action could not be performed, semantically incorrect, or failed business validation.

## Activate plan
POST /v1/billing/plans/{id}/activate
Activates a plan, by ID.
Responses: 204: A successful request returns the HTTP `204 No Content` status code with no JSON response body. ; 401: Authentication failed due to missing authorization header, or invalid authentication credentials. ; 403: Authorization failed due to insufficient permissions. ; 404: The specified resource does not exist. ; 422: The requested action could not be performed, semantically incorrect, or failed business validation. ; 500: An internal server error has occurred.

## Deactivate plan
POST /v1/billing/plans/{id}/deactivate
Deactivates a plan, by ID.
Responses: 204: A successful request returns the HTTP `204 No Content` status code with no JSON response body. ; 401: Authentication failed due to missing authorization header, or invalid authentication credentials. ; 403: Authorization failed due to insufficient permissions. ; 404: The specified resource does not exist. ; 422: The requested action could not be performed, semantically incorrect, or failed business validation. ; 500: An internal server error has occurred.

## Update pricing
POST /v1/billing/plans/{id}/update-pricing-schemes
Updates pricing for a plan. For example, you can update a regular billing cycle from $5 per month to $7 per month.
Responses: 204: A successful request returns the HTTP `204 No Content` status code with no JSON response body. ; 400: Bad Request. Request is not well-formed, syntactically incorrect, or violates schema. ; 401: Authentication failed due to missing authorization header, or invalid authentication credentials. ; 403: Authorization failed due to insufficient permissions. ; 404: The specified resource does not exist. ; 422: The requested action could not be performed, semantically incorrect, or failed business validation.

## Create subscription
POST /v1/billing/subscriptions
Creates a subscription.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows subscription details. ; 201: A successful request returns the HTTP `201 Created` status code and a JSON response body that shows subscription details. ; 400: Bad Request. Request is not well-formed, syntactically incorrect, or violates schema. ; 401: Authentication failed due to missing authorization header, or invalid authentication credentials. ; 403: Authorization failed due to insufficient permissions. ; 422: The requested action could not be performed, semantically incorrect, or failed business validation.

## Show subscription details
GET /v1/billing/subscriptions/{id}
Shows details for a subscription, by ID.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows subscription details. ; 401: Authentication failed due to missing authorization header, or invalid authentication credentials. ; 403: Authorization failed due to insufficient permissions. ; 404: The specified resource does not exist. ; 500: An internal server error has occurred.

## Update subscription
PATCH /v1/billing/subscriptions/{id}
Updates a subscription which could be in ACTIVE or SUSPENDED status. You can override plan level default attributes by providing customised values for plan path in the patch request. You cannot update attributes that have already completed (Example - trial cycles can’t be updated if completed). Once overridden, changes to plan resource will not impact subscription. Any price update will not impact billing cycles within next 10 days (Applicable only for subscriptions funded by PayPal account). Following are the fields eligible for patch. Attribute or object Operations billing_info.outstanding_balance replace custom_id add,replace plan.billing_cycles[@sequence==n]. pricing_scheme.fixed_price add,replace plan.billing_cycles[@sequence==n]. pricing_scheme.tiers replace plan.billing_cycles[@sequence==n]. total_cycles replace plan.payment_preferences. auto_bill_outstanding replace plan.payment_preferences. payment_failure_threshold replace plan.taxes.inclusive add,replace plan.taxes.percentage add,replace shipping_amount add,replace start_time replace subscriber.shipping_address add,replace subscriber.payment_source (for subscriptions funded by card payments) replace
Responses: 204: A successful request returns the HTTP `204 No Content` status code with no JSON response body. ; 400: Request is not well-formed, syntactically incorrect, or violates schema. ; 401: Authentication failed due to missing authorization header, or invalid authentication credentials. ; 403: Authorization failed due to insufficient permissions. ; 404: The specified resource does not exist. ; 422: The requested action could not be performed, semantically incorrect, or failed business validation.

## Revise plan or quantity of subscription
POST /v1/billing/subscriptions/{id}/revise
Updates the quantity of the product or service in a subscription. You can also use this method to switch the plan and update the `shipping_amount`, `shipping_address` values for the subscription. This type of update requires the buyer's consent.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows subscription details. ; 400: Bad Request. Request is not well-formed, syntactically incorrect, or violates schema. ; 401: Authentication failed due to missing authorization header, or invalid authentication credentials. ; 403: Authorization failed due to insufficient permissions. ; 404: The specified resource does not exist. ; 422: The requested action could not be performed, semantically incorrect, or failed business validation.

## Suspend subscription
POST /v1/billing/subscriptions/{id}/suspend
Suspends the subscription.
Responses: 204: A successful request returns the HTTP `204 No Content` status code with no JSON response body. ; 400: Bad Request. Request is not well-formed, syntactically incorrect, or violates schema. ; 401: Authentication failed due to missing authorization header, or invalid authentication credentials. ; 403: Authorization failed due to insufficient permissions. ; 404: The specified resource does not exist. ; 422: The requested action could not be performed, semantically incorrect, or failed business validation.

## Cancel subscription
POST /v1/billing/subscriptions/{id}/cancel
Cancels the subscription.
Responses: 204: A successful request returns the HTTP `204 No Content` status code with no JSON response body. ; 400: Bad Request. Request is not well-formed, syntactically incorrect, or violates schema. ; 401: Authentication failed due to missing authorization header, or invalid authentication credentials. ; 403: Authorization failed due to insufficient permissions. ; 404: The specified resource does not exist. ; 422: The requested action could not be performed, semantically incorrect, or failed business validation.

## Activate subscription
POST /v1/billing/subscriptions/{id}/activate
Activates the subscription.
Responses: 204: A successful request returns the HTTP `204 No Content` status code with no JSON response body. ; 400: Bad Request. Request is not well-formed, syntactically incorrect, or violates schema. ; 401: Authentication failed due to missing authorization header, or invalid authentication credentials. ; 403: Authorization failed due to insufficient permissions. ; 404: The specified resource does not exist. ; 422: The requested action could not be performed, semantically incorrect, or failed business validation.

## Capture authorized payment on subscription
POST /v1/billing/subscriptions/{id}/capture
Captures an authorized payment from the subscriber on the subscription.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows subscription details. ; 202: Request Accepted. ; 400: Bad Request. Request is not well-formed, syntactically incorrect, or violates schema. ; 401: Authentication failed due to missing authorization header, or invalid authentication credentials. ; 403: Authorization failed due to insufficient permissions. ; 404: The specified resource does not exist.

## List transactions for subscription
GET /v1/billing/subscriptions/{id}/transactions
Lists transactions for a subscription.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows subscription details. ; 400: Bad Request. Request is not well-formed, syntactically incorrect, or violates schema. ; 401: Authentication failed due to missing authorization header, or invalid authentication credentials. ; 403: Authorization failed due to insufficient permissions. ; 404: The specified resource does not exist. ; 500: An internal server error has occurred.
