source: https://developer.paypal.com/docs/api/shipping_shipment_tracking_v1
# Shipment Tracking
Merchants can use the PayPal Add Tracking API to manage tracking information. Merchants can add tracking numbers and associated information to PayPal. There are 2 ways in which tracking details can be shared to PayPal. If you have a legacy integration that doesn't use the Orders v2 API, share tracking details through the Add Shipping Tracking API . If you are using the Orders v2 API, share tracking details through the Orders v2 API .After adding these details to PayPal, merchants can: Update tracking details. Show tracking details. Cancel tracking numbers. For more information, see the Add Tracking API Overview and Add Tracking API Integration Guide .

## Add tracking information for multiple PayPal transactions
POST /v1/shipping/trackers-batch
Deprecation notice: Adding tracking details for an order through /v1/shipping/trackers-batch is deprecated as its a legacy way of integration. Use the new Orders v2 API to share tracking details with PayPal. Adds tracking information, with or without tracking numbers, for multiple PayPal transactions. Accepts up to 20 tracking IDs. For more information, see Add tracking information with tracking numbers and Add tracking information without tracking numbers .
Responses: 200: A successful request returns the HTTP 200 OK status code and a JSON response body that shows tracking information. ; 400: The request is not well-formed, syntactically incorrect, or violates schema. ; 403: The authorization failed due to insufficient permissions. ; 404: The specified resource does not exist. ; 500: An internal server error has occurred. ; default: The error response.

## Add tracking information for PayPal transaction
POST /v1/shipping/trackers
Adds tracking information for a PayPal transaction.
Responses: 200: A successful request returns the HTTP 200 OK status code and a JSON response body that shows tracking information. ; default: The error response.

## List tracking information
GET /v1/shipping/trackers
Lists tracking information that meet search criteria. The tracking ID is required but the tracking number is optional.
Responses: 200: A successful request returns the HTTP 200 OK status code and a JSON response body that lists tracking information that meets search criteria. ; default: The error response.

## Update or cancel tracking information for PayPal transaction
PUT /v1/shipping/trackers/{id}
Updates or cancels the tracking information for a PayPal transaction, by ID. To cancel tracking information, call this method and set the status to CANCELLED. For more information, see Update or cancel tracking information .
Responses: 204: A successful request returns the HTTP 204 OK status code with no JSON response body. ; default: The error response.

## Show tracking information
GET /v1/shipping/trackers/{id}
Shows tracking information, by tracker ID, for a PayPal transaction.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows tracking information. ; default: The error response.
