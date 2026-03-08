# Deployment Guide

## Prerequisites

- Python 3.12+
- Node.js 20+
- AWS account with Bedrock access (for Nova models)
- Docker (optional, for containerized deployment)
- Terraform (optional, for AWS infrastructure)

---

## Local Development

### 1. Backend

```bash
# From project root
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS/Linux

pip install -r requirements.txt

# Copy environment config
cp .env.example .env
# Edit .env with your AWS credentials (optional — simulator works without AWS)

# Start the backend
uvicorn backend.app:app --reload --port 8000
```

The API is available at `http://localhost:8000`. Interactive docs at `http://localhost:8000/docs`.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Dashboard opens at `http://localhost:3000`.

### 3. Run Tests

```bash
pytest tests/ -v
```

---

## Docker Deployment

```bash
# Build and start both services
docker compose up --build

# Backend: http://localhost:8000
# Frontend: http://localhost:3000
```

---

## AWS Deployment

### 1. Initialize Terraform

```bash
cd infrastructure/terraform
terraform init
terraform plan -var="aws_region=us-east-1"
terraform apply
```

This creates: VPC, ECS cluster, S3 bucket, Kinesis stream, IAM roles, CloudWatch logs.

### 2. Push Docker Images to ECR

```bash
# Authenticate Docker with ECR
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <account-id>.dkr.ecr.us-east-1.amazonaws.com

# Build and push
docker build -f Dockerfile.backend -t <account-id>.dkr.ecr.us-east-1.amazonaws.com/uav-mission-copilot/backend:latest .
docker push <account-id>.dkr.ecr.us-east-1.amazonaws.com/uav-mission-copilot/backend:latest
```

### 3. Enable Amazon Nova Models

1. Go to AWS Console → Amazon Bedrock → Model access
2. Request access to:
   - **Amazon Nova Lite** (`amazon.nova-lite-v1:0`)
   - **Amazon Nova Multimodal Embeddings** (`amazon.nova-embed-multimodal-v1:0`)
3. Wait for approval (usually instant)

### 4. CI/CD

Push to `main` branch triggers GitHub Actions pipeline:
- Runs backend tests
- Builds frontend
- Builds & pushes Docker images to ECR
- Deploys to ECS

Configure GitHub secrets:
- `AWS_ROLE_ARN`: IAM role ARN for OIDC federation

---

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `AWS_REGION` | AWS region | `us-east-1` |
| `NOVA_MODEL_ID` | Nova reasoning model | `amazon.nova-lite-v1:0` |
| `NOVA_EMBEDDING_MODEL_ID` | Nova embedding model | `amazon.nova-embed-multimodal-v1:0` |
| `DEBUG` | Enable debug logging | `false` |
| `HOST` | Backend host | `0.0.0.0` |
| `PORT` | Backend port | `8000` |
