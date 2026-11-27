---
name: serverless-deployment
description: >-
  Use this skill when setting up, deploying, or debugging serverless functions (AWS Lambda, GCP Functions, etc.).
---

# Serverless Deployment

Guidelines for serverless architectures:
1. Keep functions stateless and idempotent.
2. Minimize deployment package size to reduce cold start times.
3. Use environment variables for configuration and secrets management.
4. Implement proper structured logging and tracing (e.g., AWS X-Ray).
5. Manage infrastructure using IaC (Terraform, Serverless Framework, SAM).
