# ---------- API ----------
resource "aws_api_gateway_rest_api" "files" {
  name = "files-api"
}

resource "aws_api_gateway_resource" "files" {
  rest_api_id = aws_api_gateway_rest_api.files.id
  parent_id   = aws_api_gateway_rest_api.files.root_resource_id
  path_part   = "files"
}

resource "aws_api_gateway_resource" "file" {
  rest_api_id = aws_api_gateway_rest_api.files.id
  parent_id   = aws_api_gateway_resource.files.id
  path_part   = "{file_id}"
}

locals {
  routes = {
    create = { resource = aws_api_gateway_resource.files.id, method = "POST" }
    status = { resource = aws_api_gateway_resource.file.id, method = "GET" }
  }
}

resource "aws_api_gateway_method" "route" {
  for_each      = local.routes
  rest_api_id   = aws_api_gateway_rest_api.files.id
  resource_id   = each.value.resource
  http_method   = each.value.method
  authorization = "NONE" # the x-user-id header is not real authentication
}

resource "aws_api_gateway_integration" "route" {
  for_each                = local.routes
  rest_api_id             = aws_api_gateway_rest_api.files.id
  resource_id             = each.value.resource
  http_method             = aws_api_gateway_method.route[each.key].http_method
  type                    = "AWS_PROXY"
  integration_http_method = "POST" # API Gateway always calls Lambda with POST
  uri                     = aws_lambda_function.api.invoke_arn
}

resource "aws_lambda_permission" "apigw" {
  statement_id  = "apigw"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.api.function_name
  principal     = "apigateway.amazonaws.com"
}

resource "aws_api_gateway_deployment" "dev" {
  rest_api_id = aws_api_gateway_rest_api.files.id
  triggers    = { redeploy = sha1(jsonencode([local.routes, aws_lambda_function.api.invoke_arn])) } # stable inputs only

  lifecycle { create_before_destroy = true }
  depends_on = [aws_api_gateway_integration.route]
}

resource "aws_api_gateway_stage" "dev" {
  rest_api_id   = aws_api_gateway_rest_api.files.id
  deployment_id = aws_api_gateway_deployment.dev.id
  stage_name    = "dev"
}
