#!/usr/bin/env bash
# Runs a one-off ECS task (migrate or seed) with the latest task definition, waits for it, prints its logs and
# fails when the container did not exit 0. Used by .github/workflows/aws.yml; run from infra/ after terraform init.
set -euo pipefail

job="$1"
cluster=$(terraform output -raw cluster)
subnets=$(terraform output -raw task_subnets)
sg=$(terraform output -raw task_security_group)
region="${AWS_REGION:-eu-north-1}"

echo "starting $job"
task=$(aws ecs run-task --cluster "$cluster" --launch-type FARGATE --task-definition "egyptora-$job" \
  --network-configuration "awsvpcConfiguration={subnets=[$subnets],securityGroups=[$sg],assignPublicIp=ENABLED}" \
  --started-by "github-$job" --query 'tasks[0].taskArn' --output text)
if [ -z "$task" ] || [ "$task" = "None" ]; then
  echo "the task did not start" >&2
  exit 1
fi
echo "task $task"

# aws ecs wait gives up after 10 minutes; a first migration plus pulling the image fits easily.
aws ecs wait tasks-stopped --cluster "$cluster" --tasks "$task"

id="${task##*/}"
echo "----- logs -----"
aws logs get-log-events --region "$region" --log-group-name /egyptora/jobs \
  --log-stream-name "jobs/$job/$id" --query 'events[].message' --output text 2>/dev/null | tr '\t' '\n' || true
echo "----------------"

code=$(aws ecs describe-tasks --cluster "$cluster" --tasks "$task" --query 'tasks[0].containers[0].exitCode' --output text)
reason=$(aws ecs describe-tasks --cluster "$cluster" --tasks "$task" --query 'tasks[0].stoppedReason' --output text)
echo "$job finished: exit code $code ($reason)"
[ "$code" = "0" ]
