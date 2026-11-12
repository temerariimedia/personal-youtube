#!/usr/bin/env python3
"""Generate Python gRPC code from .proto files for all services."""

import os
import subprocess
import sys
from pathlib import Path


def generate_proto(service_name: str, proto_dir: Path) -> None:
    """Generate Python gRPC code for a service."""
    proto_files = list(proto_dir.glob("*.proto"))
    
    if not proto_files:
        print(f"Warning: No .proto files found in {proto_dir}")
        return
    
    generated_dir = proto_dir / "generated"
    generated_dir.mkdir(exist_ok=True)
    
    # Generate Python code from proto files
    for proto_file in proto_files:
        print(f"Generating code for {service_name}: {proto_file.name}")
        
        cmd = [
            sys.executable,
            "-m",
            "grpc_tools.protoc",
            f"-I{proto_dir}",
            f"--python_out={generated_dir}",
            f"--grpc_python_out={generated_dir}",
            str(proto_file),
        ]
        
        try:
            result = subprocess.run(
                cmd,
                check=True,
                capture_output=True,
                text=True,
            )
            print(f"✓ Generated {proto_file.name}")
        except subprocess.CalledProcessError as e:
            print(f"✗ Error generating {proto_file.name}: {e.stderr}")
            sys.exit(1)
    
    # Create __init__.py in generated directory
    init_file = generated_dir / "__init__.py"
    if not init_file.exists():
        init_file.write_text('"""Generated gRPC code."""\n')


def main():
    """Generate proto code for all services."""
    script_dir = Path(__file__).parent
    services_dir = script_dir.parent
    
    services = ["upload-service", "transcode-service", "metadata-service", "search-service"]
    
    print("Generating gRPC code from .proto files...\n")
    
    for service_name in services:
        proto_dir = services_dir / service_name / "proto"
        
        if not proto_dir.exists():
            print(f"Warning: {proto_dir} does not exist, skipping")
            continue
        
        generate_proto(service_name, proto_dir)
    
    print("\n✓ All proto files generated successfully")


if __name__ == "__main__":
    main()
