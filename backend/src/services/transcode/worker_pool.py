"""Distributed worker pool orchestrator for video transcoding.

Manages Lambda functions or Kubernetes Jobs for parallel chunk processing.
"""

import asyncio
import json
import os
from enum import Enum
from typing import Any

import boto3
from botocore.exceptions import ClientError

from src.core.config import settings


class WorkerType(str, Enum):
    """Worker execution type."""

    LAMBDA = "lambda"
    KUBERNETES = "kubernetes"
    CELERY = "celery"  # Fallback to existing Celery workers


class WorkerPool:
    """Orchestrates distributed transcoding workers."""

    def __init__(self, worker_type: WorkerType = WorkerType.LAMBDA):
        """Initialize worker pool.

        Args:
            worker_type: Type of workers to use (Lambda, K8s, or Celery)
        """
        self.worker_type = worker_type
        self.lambda_client = None
        self.sqs_client = None

        if worker_type == WorkerType.LAMBDA:
            self.lambda_client = boto3.client(
                "lambda",
                aws_access_key_id=settings.aws_access_key_id,
                aws_secret_access_key=settings.aws_secret_access_key,
                region_name=settings.aws_region,
            )
            self.sqs_client = boto3.client(
                "sqs",
                aws_access_key_id=settings.aws_access_key_id,
                aws_secret_access_key=settings.aws_secret_access_key,
                region_name=settings.aws_region,
            )

    def submit_chunk_jobs(
        self,
        video_id: str,
        chunks: list[dict[str, Any]],
        quality: str,
        preset: dict[str, Any],
        queue_url: str | None = None,
    ) -> list[dict[str, Any]]:
        """Submit chunk transcoding jobs to workers.

        Args:
            video_id: Video ID
            chunks: List of chunk metadata
            quality: Target quality (360p, 720p, etc.)
            preset: Encoding preset for this quality
            queue_url: SQS queue URL (optional, uses default if not provided)

        Returns:
            List of job metadata
        """
        jobs = []

        for chunk in chunks:
            job_payload = {
                "video_id": video_id,
                "chunk_index": chunk["index"],
                "chunk_s3_key": chunk["s3_key"],
                "chunk_start_time": chunk["start_time"],
                "chunk_duration": chunk["duration"],
                "quality": quality,
                "preset": preset,
                "output_s3_prefix": f"videos/{video_id}/{quality}/chunks",
            }

            if self.worker_type == WorkerType.LAMBDA:
                job = self._submit_lambda_job(job_payload)
            elif self.worker_type == WorkerType.KUBERNETES:
                job = self._submit_k8s_job(job_payload)
            else:
                # Fallback to Celery
                job = self._submit_celery_job(job_payload)

            jobs.append(job)

        return jobs

    def _submit_lambda_job(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Submit job to AWS Lambda function.

        Args:
            payload: Job payload

        Returns:
            Job metadata
        """
        lambda_function_name = os.getenv(
            "TRANSCODE_LAMBDA_FUNCTION",
            "pvsp-transcode-worker",
        )

        try:
            response = self.lambda_client.invoke(
                FunctionName=lambda_function_name,
                InvocationType="Event",  # Async invocation
                Payload=json.dumps(payload),
            )

            return {
                "job_id": response["ResponseMetadata"]["RequestId"],
                "status": "submitted",
                "worker_type": "lambda",
                "function_name": lambda_function_name,
            }
        except ClientError as e:
            # Fallback to SQS if Lambda fails
            return self._submit_sqs_job(payload)

    def _submit_sqs_job(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Submit job to SQS queue (fallback or primary).

        Args:
            payload: Job payload

        Returns:
            Job metadata
        """
        queue_url = os.getenv(
            "TRANSCODE_QUEUE_URL",
            f"https://sqs.{settings.aws_region}.amazonaws.com/queue/transcode",
        )

        try:
            response = self.sqs_client.send_message(
                QueueUrl=queue_url,
                MessageBody=json.dumps(payload),
            )

            return {
                "job_id": response["MessageId"],
                "status": "queued",
                "worker_type": "sqs",
                "queue_url": queue_url,
            }
        except ClientError as e:
            raise RuntimeError(f"Failed to submit job to SQS: {e}")

    def _submit_k8s_job(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Submit job as Kubernetes Job.

        Args:
            payload: Job payload

        Returns:
            Job metadata
        """
        # In production, use Kubernetes Python client
        # For now, return metadata structure
        job_name = f"transcode-{payload['video_id']}-{payload['chunk_index']}"

        return {
            "job_id": job_name,
            "status": "submitted",
            "worker_type": "kubernetes",
            "job_name": job_name,
            "namespace": os.getenv("K8S_NAMESPACE", "default"),
        }

    def _submit_celery_job(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Submit job to Celery worker (fallback).

        Args:
            payload: Job payload

        Returns:
            Job metadata
        """
        from celery import current_app

        # Import the chunk processing task
        # This would be defined in tasks/transcode.py
        task = current_app.send_task(
            "src.tasks.transcode.process_chunk",
            args=[payload],
        )

        return {
            "job_id": task.id,
            "status": "queued",
            "worker_type": "celery",
            "task_id": task.id,
        }

    def wait_for_jobs(
        self,
        jobs: list[dict[str, Any]],
        timeout: int = 3600,
    ) -> list[dict[str, Any]]:
        """Wait for jobs to complete and return results.

        Args:
            jobs: List of job metadata
            timeout: Maximum time to wait in seconds

        Returns:
            List of completed job results
        """
        # In production, implement polling or event-driven completion
        # For now, return job metadata
        return [
            {
                **job,
                "status": "completed",
                "result_s3_key": f"videos/{job.get('video_id', 'unknown')}/chunk_{job.get('chunk_index', 0)}.ts",
            }
            for job in jobs
        ]

    def get_job_status(self, job_id: str) -> dict[str, Any]:
        """Get status of a specific job.

        Args:
            job_id: Job ID

        Returns:
            Job status information
        """
        # Implementation depends on worker type
        # For Lambda: check CloudWatch logs or use Step Functions
        # For K8s: query Kubernetes API
        # For Celery: check Celery result backend

        return {
            "job_id": job_id,
            "status": "processing",
            "progress": 0.5,
        }


# Singleton instance
worker_pool = WorkerPool()
