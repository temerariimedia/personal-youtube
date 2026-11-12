module "eks" {
  source = "terraform-aws-modules/eks/aws"
  version = "~> 19.0"

  cluster_name    = var.cluster_name
  cluster_version = "1.28"

  vpc_id     = module.vpc.vpc_id
  subnet_ids = module.vpc.private_subnets

  cluster_endpoint_public_access = true

  # Node groups
  eks_managed_node_groups = {
    main = {
      min_size     = 2
      max_size     = 10
      desired_size = 3

      instance_types = var.node_group_instance_types
      capacity_type  = "ON_DEMAND"
    }

    transcoding = {
      min_size     = 0
      max_size     = 50
      desired_size = 0

      instance_types = ["c5.xlarge", "c5.2xlarge"]  # Compute-optimized for transcoding
      capacity_type  = "SPOT"  # Use spot instances for cost savings
      labels = {
        workload = "transcoding"
      }
    }
  }

  tags = {
    Environment = var.environment
    Project     = "PVSP"
  }
}
