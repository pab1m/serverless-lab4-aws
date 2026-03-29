variable "table_name" {
  description = "The unique name of the DynamoDB table"
  type        = string
}

resource "aws_dynamodb_table" "main" {
  name         = var.table_name
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "idempotency_key"

  attribute {
    name = "idempotency_key"
    type = "S"
  }

  # TTL — автоматично видаляє старі ключі через N секунд (опційно)
  ttl {
    attribute_name = "expires_at"
    enabled        = true
  }

  tags = {
    Lab     = "serverless-lab4"
    Variant = "15"
  }
}

output "table_name" {
  value = aws_dynamodb_table.main.name
}

output "table_arn" {
  value = aws_dynamodb_table.main.arn
}