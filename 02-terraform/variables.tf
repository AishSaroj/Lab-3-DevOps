variable "docker_host" {
  description = "Docker daemon endpoint. Windows native: npipe:////./pipe/docker_engine ; Linux/container: unix:///var/run/docker.sock"
  type        = string
  default     = "npipe:////./pipe/docker_engine"
}

variable "environment" {
  description = "Deployment environment name (used in names and labels)"
  type        = string
  default     = "dev"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging or prod."
  }
}

variable "replicas" {
  description = "Number of application containers behind the load balancer (horizontal scaling)"
  type        = number
  default     = 3

  validation {
    condition     = var.replicas >= 1 && var.replicas <= 10
    error_message = "replicas must be between 1 and 10."
  }
}

variable "app_version" {
  description = "Version string injected into the application"
  type        = string
  default     = "1.0.0"
}

variable "lb_port" {
  description = "Host port the load balancer is published on"
  type        = number
  default     = 8090
}

variable "app_memory_mb" {
  description = "Memory limit per app container (MB)"
  type        = number
  default     = 256
}

variable "feature_flags" {
  description = "Feature flags injected as FLAG_<NAME> env vars"
  type        = map(bool)
  default = {
    new_ui_banner = false
    dark_mode     = false
  }
}
