source: https://developer.paypal.com/docs/api/customer_partner_referrals_v2
# Partner Referrals
Use the Partner Referrals API to add PayPal seller accounts to PayPal Complete Payments Platform for Marketplaces and Platforms. Important: This endpoint is available to approved partners only. Fill out this form to get approved and a PayPal representative will reach out to you shortly. For more information about partner integrations and onboarding sellers, see PayPal Complete Payments Platform for Marketplaces and Platforms.

## Create partner referral
POST /v2/customer/partner-referrals
Creates a partner referral that is shared by the partner or API caller. The partner referral is used to onboard the seller, and contains the seller's personal, business, financial and operations.
Responses: 201: A successful request returns the HTTP `201 Created` status code and a JSON response body that contains a HATEOAS link to show the referral data and an `action_url` to which you redirect the customer i ; 400: Request is not well-formed, syntactically incorrect, or violates schema. ; 401: The API call is not authorized. ; 403: Authorization failed due to insufficient permissions or missing scopes on the caller account. ; 422: The caller is not a business account or the account is closed or locked. ; 500: An internal server error has occurred.

## Show referral data
GET /v2/customer/partner-referrals/{partner_referral_id}
Shows details by ID for referral data that was shared by the partner or API caller.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows referral data. ; 401: The API call is not authorized. ; 403: Authorization failed due to insufficient permissions or missing scopes on the caller Account. ; 500: An internal server error has occurred.
