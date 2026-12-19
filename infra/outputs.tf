output "api_base" {
  value = "http://127.0.0.1:4566/restapis/${aws_api_gateway_rest_api.files.id}/${aws_api_gateway_stage.dev.stage_name}/_user_request_"
}
