"""Chaos Monkey service for resilience testing."""

import asyncio
import random
import time
from typing import Any

import httpx
from kubernetes import client, config


class ChaosMonkey:
    """Chaos engineering service for testing system resilience."""

    def __init__(self):
        """Initialize Chaos Monkey."""
        self.k8s_client = None
        self.enabled = False
        self.chaos_interval = 300  # 5 minutes
        self.termination_probability = 0.1  # 10% chance per interval

    def initialize_k8s(self) -> None:
        """Initialize Kubernetes client."""
        try:
            config.load_incluster_config()
        except config.ConfigException:
            try:
                config.load_kube_config()
            except Exception:
                # Not in K8s environment
                pass

        if config:
            self.k8s_client = client.AppsV1Api()

    async def terminate_random_pod(
        self,
        namespace: str = "pvsp",
        label_selector: str | None = None,
    ) -> dict[str, Any]:
        """Randomly terminate a pod.

        Args:
            namespace: Kubernetes namespace
            label_selector: Label selector for pods

        Returns:
            Termination result
        """
        if not self.k8s_client:
            return {"success": False, "error": "K8s client not initialized"}

        try:
            v1 = client.CoreV1Api()
            pods = v1.list_namespaced_pod(
                namespace=namespace,
                label_selector=label_selector,
            )

            if not pods.items:
                return {"success": False, "error": "No pods found"}

            # Select random pod
            pod = random.choice(pods.items)

            # Delete pod (K8s will automatically recreate it)
            v1.delete_namespaced_pod(
                name=pod.metadata.name,
                namespace=namespace,
            )

            return {
                "success": True,
                "pod_name": pod.metadata.name,
                "namespace": namespace,
                "action": "terminated",
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def simulate_network_partition(
        self,
        service_name: str,
        namespace: str = "pvsp",
    ) -> dict[str, Any]:
        """Simulate network partition by blocking service communication.

        Args:
            service_name: Service to partition
            namespace: Kubernetes namespace

        Returns:
            Partition result
        """
        # In production, this would use NetworkPolicy or service mesh
        # For now, return metadata
        return {
            "success": True,
            "service": service_name,
            "action": "network_partition",
            "note": "Requires NetworkPolicy or service mesh configuration",
        }

    async def inject_latency(
        self,
        service_name: str,
        latency_ms: int = 1000,
        duration: int = 60,
    ) -> dict[str, Any]:
        """Inject latency into service calls.

        Args:
            service_name: Service name
            latency_ms: Latency in milliseconds
            duration: Duration in seconds

        Returns:
            Latency injection result
        """
        # In production, use service mesh (Istio/Linkerd) for latency injection
        return {
            "success": True,
            "service": service_name,
            "latency_ms": latency_ms,
            "duration": duration,
            "note": "Requires service mesh for actual injection",
        }

    async def simulate_database_failure(
        self,
        duration: int = 30,
    ) -> dict[str, Any]:
        """Simulate database connection failure.

        Args:
            duration: Failure duration in seconds

        Returns:
            Failure simulation result
        """
        # In production, use database proxy or connection pool settings
        return {
            "success": True,
            "action": "database_failure",
            "duration": duration,
            "note": "Requires database proxy configuration",
        }

    async def run_chaos_loop(self) -> None:
        """Run continuous chaos experiments."""
        while self.enabled:
            try:
                # Random chance to trigger chaos
                if random.random() < self.termination_probability:
                    # Randomly select chaos action
                    actions = [
                        self.terminate_random_pod,
                        self.simulate_network_partition,
                        self.inject_latency,
                    ]

                    action = random.choice(actions)
                    if action == self.terminate_random_pod:
                        await action(namespace="pvsp")
                    elif action == self.simulate_network_partition:
                        await action("metadata-service")
                    elif action == self.inject_latency:
                        await action("search-service", latency_ms=500)

                await asyncio.sleep(self.chaos_interval)
            except Exception as e:
                print(f"Chaos experiment error: {e}")
                await asyncio.sleep(60)


# Singleton instance
chaos_monkey = ChaosMonkey()
