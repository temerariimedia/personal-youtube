# YouTube-Grade Infrastructure

This directory contains the infrastructure as code and Kubernetes manifests for the transformed platform.

## Structure

- `terraform/` - Terraform modules for AWS infrastructure
- `kubernetes/` - Kubernetes manifests for all services
- `chaos/` - Chaos engineering experiments

## Deployment

### Prerequisites

- Terraform >= 1.0
- kubectl configured for EKS cluster
- AWS credentials configured

### Terraform Deployment

```bash
cd infrastructure/terraform
terraform init
terraform plan
terraform apply
```

### Kubernetes Deployment

```bash
kubectl apply -f infrastructure/kubernetes/
```

## Services

- Upload Service (gRPC port 50051)
- Transcode Service (gRPC port 50052)
- Metadata Service (gRPC port 50053)
- Search Service (gRPC port 50054)

## Infrastructure Components

- EKS Cluster with auto-scaling node groups
- RDS MySQL for database
- ElastiCache Redis for HyperLogLog counters
- OpenSearch for vector search
- S3 buckets for video storage
- Application Load Balancer for ingress
