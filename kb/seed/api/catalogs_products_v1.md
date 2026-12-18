source: https://developer.paypal.com/docs/api/catalogs_products_v1
# Catalog Products
Merchants can use the Catalog Products API to create products, which are goods and services.

## Create product
POST /v1/catalogs/products
Creates a product.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows product details. ; 201: A successful request returns the HTTP `201 Created` status code and a JSON response body that shows product details. ; 400: Bad Request. Request is not well-formed, syntactically incorrect, or violates schema. ; 401: Authentication failed due to missing authorization header, or invalid authentication credentials. ; 403: Authorization failed due to insufficient permissions. ; 422: The requested action could not be performed, semantically incorrect, or failed business validation.

## List products
GET /v1/catalogs/products
Lists products.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that lists products with details. ; 400: Bad Request. Request is not well-formed, syntactically incorrect, or violates schema. ; 401: Authentication failed due to missing authorization header, or invalid authentication credentials. ; 403: Authorization failed due to insufficient permissions. ; 500: An internal server error has occurred.

## Show product details
GET /v1/catalogs/products/{product_id}
Shows details for a product, by ID.
Responses: 200: A successful request returns the HTTP `200 OK` status code and a JSON response body that shows product details. ; 401: Authentication failed due to missing authorization header, or invalid authentication credentials. ; 403: Authorization failed due to insufficient permissions. ; 404: The specified resource does not exist. ; 500: An internal server error has occurred.

## Update product
PATCH /v1/catalogs/products/{product_id}
Updates a product, by ID. You can patch these attributes and objects: Attribute or object Operations description add, replace, remove category add, replace, remove image_url add, replace, remove home_url add, replace, remove
Responses: 204: A successful request returns the HTTP `204 No Content` status code with no JSON response body. ; 400: Bad Request. Request is not well-formed, syntactically incorrect, or violates schema. ; 401: Authentication failed due to missing authorization header, or invalid authentication credentials. ; 403: Authorization failed due to insufficient permissions. ; 404: The specified resource does not exist. ; 422: The requested action could not be performed, semantically incorrect, or failed business validation.
