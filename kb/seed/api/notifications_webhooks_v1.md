source: https://developer.paypal.com/docs/api/notifications_webhooks_v1
# Webhooks Management
The PayPal REST APIs use webhooks for event notification. Webhooks are HTTP callbacks that receive notification messages for events. After you configure a webhook listener for your app, you can create a webhook , which subscribes the webhook listener for your app to events. The notifications namespace contains resource collections for webhooks.

## Create webhook
POST /v1/notifications/webhooks
Subscribes your webhook listener to events.
Responses: 201: A successful request returns the HTTP `201 Created` status code and a JSON response body with a `webhook` object that includes the webhook ID for later use. ; default: The error response.

## List webhooks
GET /v1/notifications/webhooks
Lists webhooks for an app.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that lists webhooks with webhook details. ; default: The error response.

## Show webhook details
GET /v1/notifications/webhooks/{webhook_id}
Shows details for a webhook, by ID.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows webhook details. ; default: The error response.

## Update webhook
PATCH /v1/notifications/webhooks/{webhook_id}
Updates a webhook to replace webhook fields with new values. Supports only the `replace` operation. Pass a `json_patch` object with `replace` operation and `path`, which is `/url` for a URL or `/event_types` for events. The `value` is either the URL or a list of events.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows webhook details. ; default: The error response.

## Delete webhook
DELETE /v1/notifications/webhooks/{webhook_id}
Deletes a webhook, by ID.
Responses: 204: A successful request returns the HTTP `204 No Content` status code with no JSON response body. ; default: The error response.

## List event subscriptions for webhook
GET /v1/notifications/webhooks/{webhook_id}/event-types
Lists event subscriptions for a webhook, by ID.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that lists event subscriptions for a webhook. ; default: The error response.

## Create webhook lookup
POST /v1/notifications/webhooks-lookup
Creates a webhook lookup. A webhook lookup ties the API caller's REST API app to the subject account (or, if no subject is specified, to the API caller's account). If a webhook event is generated for an event that is tied to the account but not to a particular REST API app (for example, payments initiated with the NVP/SOAP APIs or through the user interface on PayPal.com), those webhook events will treated as if they were intended for the REST API app registered in the webhook lookup instead. Webhook events will then be delivered to any webhooks registered to that REST API app.
Responses: 201: A successful request returns the HTTP `201 Created` status code and a JSON response body that shows webhook lookup details. ; default: The error response.

## List webhook lookups
GET /v1/notifications/webhooks-lookup
Lists webhook lookups.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that lists webhook lookups with webhook lookup details. ; default: The error response.

## Show webhook lookup details
GET /v1/notifications/webhooks-lookup/{webhook_lookup_id}
Shows details for a webhook lookup, by ID.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows webhook lookup details. ; default: The error response.

## Delete webhook lookup
DELETE /v1/notifications/webhooks-lookup/{webhook_lookup_id}
Deletes a webhook lookup, by ID.
Responses: 204: A successful request returns the HTTP `204 No Content` status code with no JSON response body. ; default: The error response.

## Verify webhook signature
POST /v1/notifications/verify-webhook-signature
Verifies a webhook signature.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows the verification status. ; default: The error response.

## List available events
GET /v1/notifications/webhooks-event-types
Lists available events to which any webhook can subscribe. For a list of supported events, see Webhook event names.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that lists available events to which any webhook can subscribe. ; default: The error response.

## List event notifications
GET /v1/notifications/webhooks-events
Lists webhooks event notifications. Use query parameters to filter the response.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that lists webhooks event notifications. ; default: The error response.

## Show event notification details
GET /v1/notifications/webhooks-events/{event_id}
Shows details for a webhooks event notification, by ID.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows webhooks event notification details. ; default: The error response.

## Resend event notification
POST /v1/notifications/webhooks-events/{event_id}/resend
Resends a webhook event notification, by ID. Any pending notifications are not resent.
Responses: 202: A successful request returns the HTTP `202 Accepted` status code and a JSON response body that shows webhook event notification details. ; default: The error response.

## Simulate webhook event
POST /v1/notifications/simulate-event
Simulates a webhook event. In the JSON request body, specify a sample payload. You need to subscribe to the following webhook events for Pay upon Invoice: Event Trigger PAYMENT.CAPTURE.COMPLETED A payment capture completes. PAYMENT.CAPTURE.DENIED A payment capture is denied. CHECKOUT.PAYMENT-APPROVAL.REVERSED PayPal reverses a payment capture.
Responses: 202: A successful request returns the HTTP `202 Accepted` status code and a JSON response body that shows details for the mock event. ; default: The error response.
