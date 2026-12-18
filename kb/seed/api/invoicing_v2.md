source: https://developer.paypal.com/docs/api/invoicing_v2
# Invoices
Use the Invoicing API to create, send, and manage invoices. You can also use the API or webhooks to track invoice payments. When you send an invoice to a customer, the invoice moves from draft to payable state. PayPal then emails the customer a link to the invoice on the PayPal website. Customers with a PayPal account can log in and pay the invoice with PayPal. Alternatively, customers can pay as a guest with a debit card or credit card. For more information, see the Invoicing Overview and the Invoicing Integration Guide .

## Create draft invoice
POST /v2/invoicing/invoices
Creates a draft invoice. To move the invoice from a draft to payable state, you must send the invoice . In the JSON request body, include invoice details including merchant information. The invoice object must include an items array. Note: The merchant that you specify in an invoice must have a PayPal account in good standing. .
Responses: 201: A successful request returns the HTTP `201 Created` status code. A JSON response body that shows invoice details is returned if you set prefer=return=representation . ; 400: Invalid request. ; 403: Authorization Error. ; 422: Unprocessable Entity. ; 500: An internal server error has occurred.

## List invoices
GET /v2/invoicing/invoices
Lists invoices. To filter the invoices that appear in the response, you can specify one or more optional query parameters.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that lists invoices with details. ; 400: Invalid request. ; 403: Authorization Error. ; 500: An internal server error has occurred.

## Send invoice
POST /v2/invoicing/invoices/{invoice_id}/send
Sends or schedules an invoice, by ID, to be sent to a customer. The action depends on the invoice issue date: If the invoice issue date is current or in the past, sends the invoice immediately. If the invoice issue date is in the future, schedules the invoice to be sent on that date. To suppress the merchant's email notification, set the `send_to_invoicer` body parameter to `false`. To send the invoice through a share link and not through PayPal, set the send_to_recipient parameter to false in the notification object. The send_to_recipient parameter does not apply to a future issue date because the invoice is scheduled to be sent through PayPal on that date. Notes: After you send an invoice, resending it has no effect. To send a notification for updates, update the invoice and set the send_to_recipient body parameter to true .
Responses: 200: A successful request returns the HTTP `200 OK` when the invoice issue date is current date. ; 202: The server has accepted the request and will execute it at a later time. ; 400: Invalid request. ; 403: Authorization Error. ; 404: Resource Not Found. ; 422: Unprocessable Entity.

## Send invoice reminder
POST /v2/invoicing/invoices/{invoice_id}/remind
Sends a reminder to the payer about an invoice, by ID. In the JSON request body, include a `notification` object that defines the subject of the reminder and other details. Notes: API caller can send only 2 reminders in a day. .
Responses: 204: A successful request returns the HTTP `204 No Content` status code with no JSON response body. ; 400: Invalid request. ; 403: Authorization Error. ; 404: Resource Not Found. ; 422: Unprocessable Entity. ; 500: An internal server error has occurred.

## Cancel sent invoice
POST /v2/invoicing/invoices/{invoice_id}/cancel
Cancels a sent invoice, by ID, and, optionally, sends a notification about the cancellation to the payer, merchant, and CC: emails.
Responses: 204: A successful request returns the HTTP `204 No Content` status code with no JSON response body. ; 400: Invalid request. ; 403: Authorization Error. ; 404: Resource Not Found. ; 422: Unprocessable Entity. ; 500: An internal server error has occurred.

## Record payment for invoice
POST /v2/invoicing/invoices/{invoice_id}/payments
Records a payment for the invoice. If no payment is due, the invoice is marked as `PAID`. Otherwise, the invoice is marked as `PARTIALLY PAID`.
Responses: 200: A successful request returns the HTTP `200 Created` status code and a reference to the recorded payment. ; 400: Invalid request. ; 403: Authorization Error. ; 404: Resource Not Found. ; 422: Unprocessable Entity. ; 500: An internal server error has occurred.

## Delete external payment
DELETE /v2/invoicing/invoices/{invoice_id}/payments/{transaction_id}
Deletes an external payment, by invoice ID and transaction ID.
Responses: 204: A successful request returns the HTTP `204 No Content` status code with no JSON response body. ; 400: Invalid request. ; 403: Authorization Error. ; 404: Resource Not Found. ; 422: Unprocessable Entity. ; 500: An internal server error has occurred.

## Record refund for invoice
POST /v2/invoicing/invoices/{invoice_id}/refunds
Records a refund for the invoice. If all payments are refunded, the invoice is marked as `REFUNDED`. Otherwise, the invoice is marked as `PARTIALLY REFUNDED`.
Responses: 200: A successful request returns the HTTP `200 Created` status code and a reference to the recorded refund. ; 400: Invalid request. ; 403: Authorization Error. ; 404: Resource Not Found. ; 422: Unprocessable Entity. ; 500: An internal server error has occurred.

## Delete external refund
DELETE /v2/invoicing/invoices/{invoice_id}/refunds/{transaction_id}
Deletes an external refund, by invoice ID and transaction ID.
Responses: 204: A successful request returns the HTTP `204 No Content` status code with no JSON response body. ; 400: Invalid request. ; 403: Authorization Error. ; 404: Resource Not Found. ; 500: An internal server error has occurred.

## Generate QR code
POST /v2/invoicing/invoices/{invoice_id}/generate-qr-code
Generates a QR code for an invoice, by ID. The QR code is a PNG image in Base64-encoded format that corresponds to the invoice ID. You can generate a QR code for an invoice and add it to a paper or PDF invoice. When customers use their mobile devices to scan the QR code, they are redirected to the PayPal mobile payment flow where they can view the invoice and pay online with PayPal or a credit card. Before you get a QR code, you must create an invoice and send an invoice to move the invoice from a draft to payable state. Do not include an email address if you do not want the invoice emailed.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows the QR code as a PNG image. ; 400: Invalid request. ; 403: Authorization Error. ; 404: Resource Not Found. ; 500: An internal server error has occurred.

## Generate invoice number
POST /v2/invoicing/generate-next-invoice-number
Generates the next invoice number that is available to the merchant. The next invoice number uses the prefix and suffix from the last invoice number and increments the number by one. For example, the next invoice number after `INVOICE-1234` is `INVOICE-1235`.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows the next invoice number. ; 400: Invalid request. ; 403: Authorization Error. ; 500: An internal server error has occurred.

## Show invoice details
GET /v2/invoicing/invoices/{invoice_id}
Shows details for an invoice, by ID.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows invoice details. ; 400: Invalid request. ; 403: Authorization Error. ; 404: Resource Not Found. ; 500: An internal server error has occurred.

## Fully update invoice
PUT /v2/invoicing/invoices/{invoice_id}
Fully updates an invoice, by ID. In the JSON request body, include a complete `invoice` object. This call does not support partial updates. Notes: API caller can change/modify recipient only 2 times in 72 hours. .
Responses: 200: A successful request returns the HTTP `200 OK` status code. A JSON response body that shows invoice details is returned if you set prefer=return=representation . ; 400: Invalid request. ; 403: Authorization Error. ; 404: Resource Not Found. ; 422: Unprocessable Entity. ; 500: An internal server error has occurred.

## Delete invoice
DELETE /v2/invoicing/invoices/{invoice_id}
Deletes a draft or scheduled invoice, by ID. Deletes invoices in the draft or scheduled state only. For invoices that have already been sent, you can cancel the invoice . After you delete a draft or scheduled invoice, you can no longer use it or show its details. However, you can reuse its invoice number.
Responses: 204: A successful request returns the HTTP `204 No Content` status code with no JSON response body. ; 400: Invalid request. ; 403: Authorization Error. ; 404: Resource Not Found. ; 500: An internal server error has occurred.

## Search for invoices
POST /v2/invoicing/search-invoices
Searches for and lists invoices that match search criteria. If you pass multiple criteria, the response lists invoices that match all criteria.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that lists the invoices that match the search criteria. ; 400: Invalid request. ; 403: Authorization Error. ; 500: An internal server error has occurred.

## List templates
GET /v2/invoicing/templates
Lists merchant-created templates with associated details. The associated details include the emails, addresses, and phone numbers from the user's PayPal profile. The user can select which values to show in the business information section of their template.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that lists invoices. ; 400: Invalid request. ; 403: Authorization Error. ; 500: An internal server error has occurred.

## Create template
POST /v2/invoicing/templates
Creates an invoice template. You can use details from this template to create an invoice. You can create up to 50 templates. Note: Every merchant starts with three PayPal system templates that are optimized for the unit type billed. The template includes `Quantity`, `Hours`, and `Amount`.
Responses: 201: A successful request returns the HTTP `201 Created` status code. A JSON response body that shows template details is returned if you set prefer=return=representation . ; 400: Invalid request. ; 403: Authorization Error. ; 422: Unprocessable Entity. ; 500: An internal server error has occurred.

## Show template details
GET /v2/invoicing/templates/{template_id}
Shows details for a template, by ID.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows template details. ; 403: Authorization Error. ; 404: Resource Not Found. ; 500: An internal server error has occurred.

## Fully update template
PUT /v2/invoicing/templates/{template_id}
Fully updates a template, by ID. In the JSON request body, include a complete `template` object. This call does not support partial updates.
Responses: 200: A successful request returns the HTTP `200 OK` status code. A JSON response body that shows template details is returned if you set prefer=return=representation . ; 400: Invalid request. ; 403: Authorization Error. ; 404: Resource Not Found. ; 500: An internal server error has occurred.

## Delete template
DELETE /v2/invoicing/templates/{template_id}
Deletes a template, by ID.
Responses: 204: A successful request returns the HTTP `204 No Content` status code with no JSON response body. ; 403: Authorization Error. ; 404: Resource Not Found. ; 500: An internal server error has occurred.

## List Connections.
GET /v2/invoicing/accounting-sync/merchant/connections
Lists connections to accounting platforms per merchant.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body. ; 400: Invalid request. ; 403: Authorization Error. ; 404: Resource Not Found. ; 500: An internal server error has occurred.

## List Connection Status for an Invoice.
GET /v2/invoicing/accounting-sync/invoices/{id}/connections
Lists connections to accounting platforms per invoice.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body. ; 400: Invalid request. ; 403: Authorization Error. ; 404: Resource Not Found. ; 500: An internal server error has occurred.
