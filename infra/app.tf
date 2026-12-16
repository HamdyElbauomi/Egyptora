# Running the site: ECS Fargate (API, worker, web, and one-off tasks for migrations and sample data),
# an Application Load Balancer, and CloudFront in front for HTTPS.

# ---------- permissions ----------

data "aws_iam_policy_document" "ecs_tasks" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}

# Used by ECS itself to start a task: pull the image, read the secrets, write logs.
resource "aws_iam_role" "execution" {
  name               = "${var.name}-task-execution"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks.json
}

resource "aws_iam_role_policy_attachment" "execution" {
  role       = aws_iam_role.execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

resource "aws_iam_role_policy" "execution_secrets" {
  name = "read-egyptora-secrets"
  role = aws_iam_role.execution.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["ssm:GetParameters"]
      Resource = "arn:aws:ssm:${var.region}:${data.aws_caller_identity.current.account_id}:parameter/${var.name}/*"
    }]
  })
}

# Used by the app's own code while it runs: the uploads bucket, nothing else.
resource "aws_iam_role" "app" {
  name               = "${var.name}-app"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks.json
}

resource "aws_iam_role_policy" "app_uploads" {
  name = "uploads-bucket"
  role = aws_iam_role.app.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
        Resource = "${aws_s3_bucket.uploads.arn}/uploads/*"
      },
      {
        Effect   = "Allow"
        Action   = ["s3:ListBucket"]
        Resource = aws_s3_bucket.uploads.arn
      },
    ]
  })
}

# ---------- containers ----------

resource "aws_ecs_cluster" "main" {
  name = var.name
}

resource "aws_cloudwatch_log_group" "app" {
  for_each          = toset(["api", "worker", "web", "jobs"])
  name              = "/${var.name}/${each.key}"
  retention_in_days = 14
}

locals {
  site_url  = "https://${aws_cloudfront_distribution.site.domain_name}"
  api_image = "${aws_ecr_repository.app["api"].repository_url}:${var.image_tag}"
  web_image = "${aws_ecr_repository.app["web"].repository_url}:${var.image_tag}"

  app_environment = [for k, v in {
    ENVIRONMENT         = "prod"
    LOG_LEVEL           = "INFO"
    DEMO_MODE           = "true" # owner decision: test payments only
    PAYMENT_PROVIDER    = "fake"
    AI_MOCK             = "false"
    EXPOSE_AI_ROUTES    = "false"
    USE_LLM             = "true" # only used when LLM_API_KEY is set; otherwise the rule-based versions answer
    LLM_BASE_URL        = var.llm_base_url
    LLM_MODEL           = var.llm_model
    LLM_DAILY_LIMIT     = "1000"
    USE_EMBEDDINGS      = "false" # place Q&A finds passages by keywords (the seed stores no embeddings)
    SMTP_HOST           = var.smtp_host
    SMTP_PORT           = "587"
    SMTP_USER           = var.smtp_user
    MAIL_FROM           = "Egyptora <${var.mail_from_address}>"
    FRONTEND_URL        = local.site_url
    PUBLIC_API_URL      = local.site_url
    CORS_ORIGINS        = jsonencode([local.site_url])
    RATE_LIMITS_ENABLED = "true"
    STORAGE_BACKEND     = "s3"
    S3_BUCKET           = aws_s3_bucket.uploads.bucket
    AWS_REGION          = var.region
    WEB_CONCURRENCY     = "2"
    GRACEFUL_TIMEOUT    = "25"
    FORWARDED_ALLOW_IPS = "*" # only the load balancer can reach the containers (security group app)
    SENTRY_RELEASE      = var.image_tag
  } : { name = k, value = v }]

  # Each task gets only the secrets it uses: the passwords for the one-off tasks stay out of the API and worker.
  one_off_secrets = ["READONLY_ROLE_PASSWORD", "SEED_PASSWORD", "ADMIN_PASSWORD"]
  secret_names    = nonsensitive(keys(local.secrets))
  app_secrets = [for k in local.secret_names : { name = k, valueFrom = aws_ssm_parameter.secret[k].arn }
  if !contains(local.one_off_secrets, k)]
  migrate_secrets = concat(local.app_secrets, [{ name = "READONLY_ROLE_PASSWORD", valueFrom = aws_ssm_parameter.secret["READONLY_ROLE_PASSWORD"].arn }])
  seed_secrets = concat(local.app_secrets, [for k in ["SEED_PASSWORD", "ADMIN_PASSWORD"] :
  { name = k, valueFrom = aws_ssm_parameter.secret[k].arn }])

  log = { for k, g in aws_cloudwatch_log_group.app : k => {
    logDriver = "awslogs"
    options   = { "awslogs-group" = g.name, "awslogs-region" = var.region, "awslogs-stream-prefix" = k }
  } }
}

resource "aws_ecs_task_definition" "api" {
  family                   = "${var.name}-api"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 512
  memory                   = 1024
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.app.arn
  container_definitions = jsonencode([{
    name             = "api"
    image            = local.api_image
    essential        = true
    portMappings     = [{ containerPort = 8000, protocol = "tcp" }]
    environment      = local.app_environment
    secrets          = local.app_secrets
    stopTimeout      = 30
    logConfiguration = local.log["api"]
  }])
}

resource "aws_ecs_task_definition" "worker" {
  family                   = "${var.name}-worker"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 256
  memory                   = 512
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.app.arn
  container_definitions = jsonencode([{
    name             = "worker"
    image            = local.api_image
    essential        = true
    command          = ["python", "-m", "scripts.worker"]
    environment      = local.app_environment
    secrets          = local.app_secrets
    stopTimeout      = 30 # the worker finishes the job in hand on SIGTERM
    logConfiguration = local.log["worker"]
  }])
}

resource "aws_ecs_task_definition" "web" {
  family                   = "${var.name}-web"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 256
  memory                   = 512
  execution_role_arn       = aws_iam_role.execution.arn
  container_definitions = jsonencode([{
    name         = "web"
    image        = local.web_image
    essential    = true
    portMappings = [{ containerPort = 8080, protocol = "tcp" }]
    # The load balancer sends /api, /uploads and /health straight to the API; nginx only needs a name it can
    # resolve at start-up for those locations.
    environment      = [{ name = "API_UPSTREAM", value = "http://${aws_lb.main.dns_name}" }]
    logConfiguration = local.log["web"]
  }])
}

# One-off tasks, started by the workflow (aws ecs run-task), never kept running.
resource "aws_ecs_task_definition" "migrate" {
  family                   = "${var.name}-migrate"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 256
  memory                   = 512
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.app.arn
  container_definitions = jsonencode([{
    name      = "migrate"
    image     = local.api_image
    essential = true
    # Migrations first, then the read-only role for AI-written SQL (its grants must be renewed after a migration
    # that recreates hotel_best_price, so it runs every time).
    command          = ["sh", "-c", "alembic upgrade head && python -m scripts.create_readonly_role"]
    environment      = local.app_environment
    secrets          = local.migrate_secrets
    logConfiguration = local.log["jobs"]
  }])
}

resource "aws_ecs_task_definition" "seed" {
  family                   = "${var.name}-seed"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 256
  memory                   = 512
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.app.arn
  container_definitions = jsonencode([{
    name      = "seed"
    image     = local.api_image
    essential = true
    # Sample data (safe to run twice), then the admin account; on a second run the admin already exists and
    # create_admin says so without failing the task.
    command          = ["sh", "-c", "python -m scripts.seed && (python -m scripts.create_admin || true)"]
    environment      = concat(local.app_environment, [{ name = "ADMIN_EMAIL", value = var.admin_email }])
    secrets          = local.seed_secrets
    logConfiguration = local.log["jobs"]
  }])
}

locals {
  services = {
    api    = { task = aws_ecs_task_definition.api.arn, count = var.api_count, port = 8000, tg = "api" }
    worker = { task = aws_ecs_task_definition.worker.arn, count = 1, port = null, tg = null }
    web    = { task = aws_ecs_task_definition.web.arn, count = 1, port = 8080, tg = "web" }
  }
}

# services_on=false on the very first deploy: everything is created but no task starts until the database has
# been migrated (the workflow handles this).
resource "aws_ecs_service" "app" {
  for_each        = local.services
  name            = each.key
  cluster         = aws_ecs_cluster.main.id
  task_definition = each.value.task
  desired_count   = var.services_on ? each.value.count : 0
  launch_type     = "FARGATE"

  network_configuration {
    subnets          = aws_subnet.public[*].id
    security_groups  = [aws_security_group.app.id]
    assign_public_ip = true # to reach ECR, SSM and the AI provider without a NAT gateway
  }

  dynamic "load_balancer" {
    for_each = each.value.tg == null ? [] : [each.value.tg]
    content {
      target_group_arn = aws_lb_target_group.app[load_balancer.value].arn
      container_name   = each.key
      container_port   = each.value.port
    }
  }

  # Rolling deploy: new tasks start and pass the health check before old ones stop (REL-003); a release that
  # never becomes healthy is rolled back by itself.
  deployment_minimum_healthy_percent = 100
  deployment_maximum_percent         = 200
  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }
  health_check_grace_period_seconds = each.value.tg == null ? null : 60
  wait_for_steady_state             = true

  depends_on = [aws_lb_listener.http]
}

# ---------- load balancer ----------

resource "aws_lb" "main" {
  name               = var.name
  load_balancer_type = "application"
  subnets            = aws_subnet.public[*].id
  security_groups    = [aws_security_group.alb.id]
  idle_timeout       = 60
}

resource "aws_lb_target_group" "app" {
  for_each             = { api = { port = 8000, path = "/health/ready" }, web = { port = 8080, path = "/" } }
  name                 = "${var.name}-${each.key}"
  port                 = each.value.port
  protocol             = "HTTP"
  target_type          = "ip"
  vpc_id               = aws_vpc.main.id
  deregistration_delay = 30 # matches the API's graceful shutdown (GRACEFUL_TIMEOUT=25)
  health_check {
    path                = each.value.path
    interval            = 15
    healthy_threshold   = 2
    unhealthy_threshold = 3
    timeout             = 5
    matcher             = "200"
  }
}

resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.main.arn
  port              = 80
  protocol          = "HTTP"
  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.app["web"].arn
  }
}

resource "aws_lb_listener_rule" "api" {
  listener_arn = aws_lb_listener.http.arn
  priority     = 10
  action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.app["api"].arn
  }
  condition {
    path_pattern {
      values = ["/api/*", "/uploads/*", "/health", "/health/*"]
    }
  }
}

# ---------- CloudFront: HTTPS for everyone, on a *.cloudfront.net address (a custom domain can be added later) ----------

data "aws_cloudfront_cache_policy" "disabled" {
  name = "Managed-CachingDisabled"
}

# Follows the origin's Cache-Control (one day when it sends none); query strings and headers stay out of the key.
data "aws_cloudfront_cache_policy" "optimized" {
  name = "Managed-CachingOptimized"
}

data "aws_cloudfront_origin_request_policy" "all_viewer" {
  name = "Managed-AllViewerExceptHostHeader"
}

resource "aws_cloudfront_distribution" "site" {
  enabled         = true
  comment         = "Egyptora"
  price_class     = "PriceClass_100"
  http_version    = "http2and3"
  is_ipv6_enabled = true

  origin {
    origin_id   = "alb"
    domain_name = aws_lb.main.dns_name
    custom_origin_config {
      http_port              = 80
      https_port             = 443
      origin_protocol_policy = "http-only"
      origin_ssl_protocols   = ["TLSv1.2"]
      origin_read_timeout    = 60 # the AI features may take a while
    }
  }

  # The app's pages and built files: nginx's Cache-Control decides (index.html never, hashed assets for a year).
  default_cache_behavior {
    target_origin_id       = "alb"
    viewer_protocol_policy = "redirect-to-https"
    allowed_methods        = ["GET", "HEAD", "OPTIONS"]
    cached_methods         = ["GET", "HEAD"]
    cache_policy_id        = data.aws_cloudfront_cache_policy.optimized.id
    compress               = true
  }

  # The API: never cached, every method, every header and query string passed on.
  ordered_cache_behavior {
    path_pattern             = "/api/*"
    target_origin_id         = "alb"
    viewer_protocol_policy   = "redirect-to-https"
    allowed_methods          = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
    cached_methods           = ["GET", "HEAD"]
    cache_policy_id          = data.aws_cloudfront_cache_policy.disabled.id
    origin_request_policy_id = data.aws_cloudfront_origin_request_policy.all_viewer.id
    compress                 = true
  }

  ordered_cache_behavior {
    path_pattern             = "/health*"
    target_origin_id         = "alb"
    viewer_protocol_policy   = "redirect-to-https"
    allowed_methods          = ["GET", "HEAD"]
    cached_methods           = ["GET", "HEAD"]
    cache_policy_id          = data.aws_cloudfront_cache_policy.disabled.id
    origin_request_policy_id = data.aws_cloudfront_origin_request_policy.all_viewer.id
  }

  # Public place photos: cached as the API says (one day).
  ordered_cache_behavior {
    path_pattern           = "/uploads/*"
    target_origin_id       = "alb"
    viewer_protocol_policy = "redirect-to-https"
    allowed_methods        = ["GET", "HEAD"]
    cached_methods         = ["GET", "HEAD"]
    cache_policy_id        = data.aws_cloudfront_cache_policy.optimized.id
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = true
  }
}
