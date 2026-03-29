variable "queue_name" {
  description = "Base name for SQS FIFO queue (без суфіксу .fifo)"
  type        = string
}

resource "aws_sqs_queue" "dlq" {
  name                        = "${var.queue_name}-dlq.fifo"
  fifo_queue                  = true
  content_based_deduplication = true

  tags = {
    Lab     = "serverless-lab4"
    Variant = "15"
  }
}

resource "aws_sqs_queue" "main" {
  name                        = "${var.queue_name}.fifo"
  fifo_queue                  = true
  content_based_deduplication = true

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.dlq.arn
    maxReceiveCount     = 3
  })

  tags = {
    Lab     = "serverless-lab4"
    Variant = "15"
  }
}

output "queue_url" {
  value = aws_sqs_queue.main.url
}

output "queue_arn" {
  value = aws_sqs_queue.main.arn
}

output "dlq_arn" {
  value = aws_sqs_queue.dlq.arn
}