# Microservices Architecture

This directory contains the microservices that replace the monolithic backend.

## Services

### Upload Service
- Handles video upload initiation and chunk management
- gRPC API on port 50051
- REST API on port 8000 (backward compatibility)

### Transcode Service
- Orchestrates distributed transcoding pipeline
- Manages chunk processing queue
- gRPC API on port 50052

### Metadata Service
- Video metadata CRUD operations
- Tag and playlist management
- gRPC API on port 50053
- REST API on port 8000

### Search Service
- Vector search operations
- Search index management
- Embedding generation
- gRPC API on port 50054
- REST API on port 8000

## Communication

- gRPC for inter-service communication (faster, smaller than REST/JSON)
- REST/JSON for external API (backward compatibility)
- Message queue (SQS/Redis) for async operations

## Building Services

Each service has its own Dockerfile and can be built independently:

```bash
docker build -t pvsp/upload-service:latest services/upload-service/
docker build -t pvsp/transcode-service:latest services/transcode-service/
```
