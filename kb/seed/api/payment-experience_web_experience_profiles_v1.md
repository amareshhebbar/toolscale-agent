source: https://developer.paypal.com/docs/api/payment-experience_web_experience_profiles_v1
# Payment Experience Web Profiles
Use the Payment Experience API to create seamless payment experience profiles. For information about how to create a PayPal payment with a web experience profile, see Web experience profiles .

## Create web experience profile
POST /v1/payment-experience/web-profiles
Creates a web experience profile. In the JSON request body, specify the profile name and details.
Responses: 200: A successful request, with or without the optional PayPal-Request-Id request header, returns the HTTP 201 Created status code and a JSON response body that shows the profile details and the ID of the  ; 201: A successful request, with or without the optional PayPal-Request-Id request header, returns the HTTP 201 Created status code and a JSON response body that shows the profile details and the ID of the  ; 500: An internal server error occurred. The request returns the HTTP `500 Internal Server Error` status code. ; default: The error response.

## List web experience profiles
GET /v1/payment-experience/web-profiles
Lists the latest 20 web experience profiles for a merchant or subject. To show details for these or additional profiles, you can show web experience profile details by ID.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that lists the latest 20 profiles that the merchant owns, with details. To show details for these or additional prof ; 500: An internal server error occurred. The request returns the HTTP `500 Internal Server Error` status code. ; default: The error response.

## Update web experience profile
PUT /v1/payment-experience/web-profiles/{id}
Updates a web experience profile, by ID. In the JSON request body, specify the profile details. If your request omits any profile parameters, any previously set values for those parameters are removed.
Responses: 204: A successful request returns the HTTP `204 No Content` status code with no JSON response body. ; 500: An internal server error occurred. The request returns the HTTP `500 Internal Server Error` status code. ; default: The error response.

## Partially update web experience profile
PATCH /v1/payment-experience/web-profiles/{id}
Partially-updates a web experience profile, by ID. In the JSON request body, specify a patch object, the path of the profile location to update, and a new value.
Responses: 204: A successful request returns the HTTP `204 No Content` status code with no JSON response body. ; 500: An internal server error occurred. The request returns the HTTP `500 Internal Server Error` status code. ; default: The error response.

## Show web experience profile details by ID
GET /v1/payment-experience/web-profiles/{id}
Shows details for a web experience profile, by ID.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows the profile details. ; 500: An internal server error occurred. The request returns the HTTP `500 Internal Server Error` status code. ; default: The error response.

## Delete web experience profile
DELETE /v1/payment-experience/web-profiles/{id}
Deletes a web experience profile, by ID.
Responses: 204: A successful request returns the HTTP `204 No Content` status code with no JSON response body. ; 500: An internal server error occurred. The request returns the HTTP `500 Internal Server Error` status code. ; default: The error response.
