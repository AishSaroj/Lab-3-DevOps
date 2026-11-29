output "load_balancer_url" {
  description = "Entry point for the application"
  value       = "http://localhost:${var.lb_port}"
}

output "app_containers" {
  description = "Names of the application replicas"
  value       = docker_container.app[*].name
}

output "replica_count" {
  value = length(docker_container.app)
}

output "network" {
  value = docker_network.app.name
}
