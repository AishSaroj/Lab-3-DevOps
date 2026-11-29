# Experiment 1 – Configuration management with Ansible

**Goal:** configure servers and deploy the app automatically with Ansible playbooks run against target nodes.

## Topology
```
 ┌───────────────┐   SSH (key auth)   ┌─────────┐  :8081
 │ ansible-control├──────────────────►│  node1  │  nginx → gunicorn → TaskApp
 │ (ansible 10.x) ├──────────────────►│  node2  │  :8082
 └───────────────┘                    └─────────┘
```
All three machines are Docker containers on one network (`labnet`). The control node creates an ed25519 key pair in a shared volume. The targets authorise only that key: password and root logins are disabled.

## What the playbooks do
| File | Purpose |
|---|---|
| `inventory.ini` | `webservers` group with node1/node2 and per-host vars |
| `group_vars/webservers.yml` | Shared variables (paths, packages, ports) |
| `playbooks/ping.yml` | Connectivity check and fact gathering |
| `playbooks/site.yml` | Main playbook: roles `common` → `webapp` → `nginx`, then a health check |
| `roles/common` | apt cache, base packages, service user, directories, SSH hardening, motd |
| `roles/webapp` | Copy the app, create a virtualenv, render the env file and supervisor program, restart through a handler |
| `roles/nginx` | Render the reverse-proxy vhost from a template, validate with `nginx -t`, reload through a handler |
| `playbooks/toggle-flag.yml` | Change a feature flag on every node |

## Run it
```powershell
cd 01-ansible
docker compose up -d --build
docker exec -it ansible-control bash

# inside the control node
ansible --version
ansible all -m ping
ansible-inventory --graph
ansible-playbook playbooks/ping.yml
ansible-playbook playbooks/site.yml --syntax-check
ansible-playbook playbooks/site.yml --check        # dry run
ansible-playbook playbooks/site.yml                # apply
ansible-playbook playbooks/site.yml                # run again: expect changed=0 (idempotent)
ansible webservers -a "supervisorctl status" -b
ansible-playbook playbooks/toggle-flag.yml -e flag=new_ui_banner -e enabled=true
exit
```
Then open http://localhost:8081 and http://localhost:8082. Each node shows its own hostname in the page footer and in the `X-Served-By` response header.

Clean up: `docker compose down -v`

## Screenshots to capture
1. `docker compose ps` showing all 3 containers
2. `ansible all -m ping` returning SUCCESS/pong
3. First `site.yml` run (play recap with `changed>0`)
4. Second `site.yml` run (play recap with `changed=0`, which shows idempotency)
5. Browser at localhost:8081 and localhost:8082
