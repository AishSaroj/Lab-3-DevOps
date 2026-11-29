locals {
  name_prefix = "taskapp-${var.environment}"
  common_labels = {
    project     = "lab3-devsecops"
    environment = var.environment
    managed_by  = "terraform"
  }
  flag_env = [for name, enabled in var.feature_flags : "FLAG_${upper(name)}=${enabled}"]
}

# ---------------------------------------------------------------- network
resource "docker_network" "app" {
  name = "${local.name_prefix}-net"

  dynamic "labels" {
    for_each = local.common_labels
    content {
      label = labels.key
      value = labels.value
    }
  }
}

# ---------------------------------------------------------------- images
resource "docker_image" "app" {
  name = "taskapp:${var.app_version}"

  build {
    context = abspath("${path.module}/../app")
    tag     = ["taskapp:${var.app_version}"]
  }

  # rebuild when application source changes
  triggers = {
    src_hash = sha1(join("", [for f in concat(["app.py", "requirements.txt", "Dockerfile"], tolist(fileset("${path.module}/../app", "templates/*")), tolist(fileset("${path.module}/../app", "static/*"))) : filesha1("${path.module}/../app/${f}")]))
  }
}

resource "docker_image" "nginx" {
  name         = "nginx:1.27-alpine"
  keep_locally = true
}

# ---------------------------------------------------------------- app tier (scalable)
resource "docker_container" "app" {
  count    = var.replicas
  name     = "${local.name_prefix}-app-${count.index + 1}"
  image    = docker_image.app.image_id
  hostname = "${local.name_prefix}-app-${count.index + 1}"
  memory   = var.app_memory_mb
  restart  = "unless-stopped"

  env = concat([
    "APP_VERSION=${var.app_version}",
    "APP_ENV=${var.environment}",
  ], local.flag_env)

  networks_advanced {
    name    = docker_network.app.id
    aliases = ["app-${count.index + 1}"]
  }

  healthcheck {
    test     = ["CMD", "python", "-c", "import urllib.request;urllib.request.urlopen('http://127.0.0.1:5000/health')"]
    interval = "15s"
    timeout  = "3s"
    retries  = 3
  }

  dynamic "labels" {
    for_each = merge(local.common_labels, { role = "app", replica = tostring(count.index + 1) })
    content {
      label = labels.key
      value = labels.value
    }
  }
}

# ---------------------------------------------------------------- load balancer
resource "docker_container" "lb" {
  name    = "${local.name_prefix}-lb"
  image   = docker_image.nginx.image_id
  restart = "unless-stopped"

  ports {
    internal = 80
    external = var.lb_port
  }

  networks_advanced {
    name = docker_network.app.id
  }

  upload {
    file = "/etc/nginx/conf.d/default.conf"
    content = templatefile("${path.module}/templates/nginx.conf.tftpl", {
      backends = [for c in docker_container.app : c.hostname]
    })
  }

  dynamic "labels" {
    for_each = merge(local.common_labels, { role = "load-balancer" })
    content {
      label = labels.key
      value = labels.value
    }
  }
}
