provider "aws" {
  region = "eu-central-1"
}

locals {
  prefix = "senchak-pavlo-15"
}

module "database" {
  source     = "../../modules/dynamodb"
  table_name = "${local.prefix}-events-table"
}

module "queue" {
  source     = "../../modules/sqs"
  queue_name = "${local.prefix}-events-queue"
}

module "backend" {
  source              = "../../modules/lambda"
  function_name       = "${local.prefix}-events-handler"
  source_file         = "${path.root}/../../src/app.py"
  dynamodb_table_arn  = module.database.table_arn
  dynamodb_table_name = module.database.table_name
  sqs_queue_url       = module.queue.queue_url
  sqs_queue_arn       = module.queue.queue_arn
}

module "api" {
  source               = "../../modules/api_gateway"
  api_name             = "${local.prefix}-http-api"
  lambda_invoke_arn    = module.backend.invoke_arn
  lambda_function_name = module.backend.function_name
}

output "api_url" {
  value = module.api.api_endpoint
}