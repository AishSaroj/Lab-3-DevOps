# Lab 3 Report – Monitoring, Logging & DevSecOps

| | |
|---|---|
| **Student** | _Name / Roll No._ |
| **Course / Section** | _…_ |
| **Date** | 29-Nov-2026 |
| **Repository** | _https://github.com/&lt;user&gt;/lab3-devsecops_ |
| **Environment** | Windows 11, Docker Desktop (WSL2 backend), Python 3.12/3.13 |

---

## 1. Objective
Design an automated, observable and secure workflow for a sample web service (**TaskApp**):
1. Automate configuration with **Ansible** and provisioning with **Terraform**
2. Make the system observable: **Prometheus + Grafana** for metrics and the **ELK stack** for centralized logs
3. Build security and quality into delivery: **CI/CD security scanning**, **feature flags**, **load testing** and **Selenium** browser automation

## 2. Architecture
```
                    ┌──────────────── GitHub Actions (DevSecOps) ────────────────┐
  git push ───────► │ gitleaks → bandit+pytest → pip-audit → trivy config ─gate─► │ build → trivy image → SBOM
                    └─────────────────────────────────────────────────────────────┘
                                             │ image
       Terraform (IaC)                       ▼                     Ansible (config mgmt)
  network + N replicas + nginx LB ──►  TaskApp (Flask)  ◄── control node ──SSH──► node1, node2
                                     │      │       │
                          /metrics   │      │ JSON  │ feature flags (file/env/API)
                                     ▼      ▼ logs  ▼
                             Prometheus   Filebeat → Logstash → Elasticsearch → Kibana
                                 │
                              Grafana        Locust (load)   Selenium (UI tests)
```
**Target application** (`app/`): Flask + gunicorn, JSON API, an HTML UI, Prometheus instrumentation, structured JSON logging, 4 feature flags, security headers, and a non-root Docker image. Unit tests: **8/8 pass**.

---

## 3. Experiment 1 – Configuration management with Ansible
**Setup.** A control node and two Ubuntu 22.04 managed nodes (containers) with SSH key authentication. The control node generates an ed25519 key, the nodes trust only that key, and password and root login are disabled.

**Playbooks and roles**
| Item | Responsibility |
|---|---|
| `inventory.ini`, `group_vars/webservers.yml` | Hosts, groups and variables |
| `roles/common` | apt cache, packages, service user, directories, SSH hardening, motd |
| `roles/webapp` | Copy the code, create the virtualenv, render the env file and supervisor config from Jinja2 templates, restart through a handler |
| `roles/nginx` | Reverse-proxy vhost template, `nginx -t` validation, reload through a handler |
| `playbooks/site.yml` | Runs the roles, then checks `/health` over HTTP with retries |
| `playbooks/toggle-flag.yml` | Changes a feature flag across the fleet |

**Commands:** `ansible all -m ping` → `ansible-playbook site.yml --syntax-check` → `--check` → apply → apply again.

**Observations**
- First run: `ok=__ changed=__ failed=0` on each node. Second run: `changed=0`, which confirms the playbooks are **idempotent**.
- Handlers fire only when a template actually changes, so services are not restarted needlessly.
- Every node serves the app on its own port (8081/8082) and sends an `X-Served-By` header, which shows the same configuration applied consistently to every node.

📷 _Screenshots: ping, first run recap, second run recap, browser on both nodes._

---

## 4. Experiment 2 – Provisioning scalable infrastructure with Terraform
**Resources** (kreuzwerker/docker provider): `docker_network`, `docker_image` (built from `app/`, rebuilt when the source hash changes), `docker_container.app` with `count = var.replicas`, and an nginx `docker_container.lb` whose upstream list comes from `templatefile()`.

**IaC practices:** typed variables with **validation** (`replicas` 1–10, `environment` ∈ dev/staging/prod), locals for common labels, `dynamic` blocks, outputs, a saved plan (`plan -out`), and pinned provider and Terraform versions.

**Lifecycle performed**
| Step | Command | Result |
|---|---|---|
| Init | `terraform init` | Provider kreuzwerker/docker 3.x installed |
| Validate | `terraform validate` | _Success_ |
| Plan | `terraform plan -out tfplan` | _Plan: 7 to add_ |
| Apply | `terraform apply tfplan` | LB at http://localhost:8090 |
| Scale out | `apply -var replicas=5` | _2 to add, 1 to change/replace (LB config)_ |
| Validation demo | `plan -var replicas=20` | Error: replicas must be between 1 and 10 |
| Destroy | `terraform destroy` | _N destroyed_ |

**Observations:** The `X-Upstream` header changes between requests, which shows nginx spreading load across replicas (`least_conn`). Scaling only needs one variable change, and Terraform computes the difference itself. State tracks every resource, so `destroy` cleans up completely.

📷 _Screenshots: init, plan, apply + outputs, docker ps, scaling plan, validation error, destroy._

---

## 5. Experiment 3 – Centralized logging with ELK
**Pipeline.** TaskApp writes structured JSON logs, and nginx writes classic *combined* access logs. **Filebeat** tails both and tags them with `log_type`, then sends them to **Logstash**, which parses them:
- App logs: `json` filter → fields `app.endpoint`, `app.status`, `app.duration_ms`, `log_level`; `date` filter sets `@timestamp`
- nginx logs: `grok %{COMBINEDAPACHELOG}` → `clientip`, `verb`, `request`, `response`, `bytes`; plus the `useragent` filter
- Events with `ERROR` level or a 5xx response get the tag `alert`

The output goes to the daily indices `taskapp-app-*` and `taskapp-nginx_access-*`. Kibana data views are created through the REST API (`setup-kibana.ps1`).

**Kibana analysis** (KQL): `log_level : "ERROR"`, `app.duration_ms > 300`, `tags : "alert"`. Lens visualizations: log volume by level, a status-code donut, average latency over time, top endpoints, all saved on the dashboard **TaskApp Logs**.

**Observations**
| Metric | Value |
|---|---|
| Documents indexed (app / nginx) | _…_ / _…_ |
| ERROR events (from `simulate_errors`) | _… (≈5% of API calls)_ |
| 4xx events (400 validation, 401 flag change, 404) | _…_ |
| Slowest endpoint (avg `duration_ms`) | _…_ |

The unstructured nginx lines become searchable fields only after grok. Structured JSON logging avoids that work entirely. The `request_id` field lets one request be traced across log lines.

📷 _Screenshots: compose ps, `_cat/indices`, Discover (JSON doc), Discover (grok fields), ERROR filter, dashboard._

---

## 6. Experiment 4 – DevSecOps: security in the CI/CD pipeline
**Pipeline** (`.github/workflows/devsecops.yml`):

| Stage | Tool | Gate |
|---|---|---|
| Secret scanning | gitleaks (full history) | Fail on any secret |
| SAST + unit tests | bandit, pytest | Fail on MEDIUM+ |
| SCA | pip-audit | Fail on any known vulnerability |
| IaC / Dockerfile | trivy config → SARIF in Code Scanning | Report |
| Image | trivy image | Fail on fixable CRITICAL |
| SBOM | trivy CycloneDX | Uploaded as an artifact |

The image build `needs:` all four scan jobs, so **nothing is built unless every security gate passes**.

**Secure pipeline practices:** a read-only default `GITHUB_TOKEN` (`permissions: contents: read`), write access to security-events only in the job that needs it, `persist-credentials: false`, pinned tool versions, timeouts, concurrency control, Dependabot for pip/Docker/Actions/Terraform, no secrets in code (the admin token comes from the environment), and a non-root container with a healthcheck.

**Security findings (real results, 29-Nov-2026)**
| # | Scan | Finding | Severity | Action |
|---|---|---|---|---|
| 1 | pip-audit (app) | **flask 3.1.2 – PYSEC-2026-2151**: `Vary: Cookie` was not set on some session-access paths, so caching proxies could cache user-specific responses | Medium | **Upgraded to flask 3.1.3**. Re-scan: *No known vulnerabilities found*. Tests 8/8 pass |
| 2 | bandit (app, 207 LOC) | No issues | – | 2 reviewed `# nosec B311` (non-crypto `random` used only for chaos flags) |
| 3 | bandit (demo) | B602 `shell=True`, B324 MD5 | HIGH ×2 | Demo: shows the gate would block |
| 4 | bandit (demo) | B506 `yaml.load`, B301 pickle, B608 SQL string, B307 `eval` | MEDIUM ×4 | Demo |
| 5 | bandit (demo) | B403, B404 imports, B105 hard-coded password | LOW ×3 | Demo |
| 6 | pip-audit (demo) | 30 known vulnerabilities in 5 packages (flask 0.12.2, requests 2.19.1, pyyaml 5.3, jinja2 2.10, urllib3 1.24.1) | – | Demo |
| 7 | trivy config | _record findings_ (expected: the Ansible node image runs as root, needed for sshd in the lab) | _…_ | Accepted risk (lab-only) |
| 8 | trivy image | _HIGH: __ CRITICAL: __ (OS packages in python:3.12-slim)_ | _…_ | _Rebuild on a patched base_ |
| 9 | gitleaks | _no leaks found_ | – | – |

**Observation:** the dependency scanner caught a real advisory in a version that had been pinned that same day. This shows why SCA must run on every build, not just once, and why Dependabot is enabled.

📷 _Screenshots: Actions run graph, failing run (flask 3.1.2), passing run (3.1.3), local scan output, SBOM artifact._

---

## 7. Experiment 5 – Monitoring with Prometheus and Grafana
**Instrumentation:** `http_requests_total` (counter), `http_request_duration_seconds` (histogram), `http_requests_in_flight`, `taskapp_items_total`, `feature_flag_enabled{flag}`, plus node-exporter host metrics.

**Prometheus:** a 5 s scrape interval, 3 jobs (prometheus, taskapp, node), recording rules for request rate, error ratio and p95, and alerts `TaskAppDown`, `HighErrorRate` (>2%), `HighLatencyP95` (>300 ms) and `HostHighCPU`.

**Grafana:** the datasource and the dashboard **"TaskApp – Service Overview"** (13 panels) are provisioned as code. It shows the four golden signals: traffic (RPS by endpoint), errors (5xx ratio, status codes), latency (p50/p95/p99), and saturation (in-flight requests, CPU, memory).

**Experiment and observations**
| Scenario | RPS | p95 latency | 5xx % | Alerts |
|---|---|---|---|---|
| Idle | _…_ | _…_ | 0 | none |
| Locust 30 users | _…_ | _…_ | 0 | none |
| + `simulate_latency` | _…_ | _… (> 300 ms)_ | 0 | HighLatencyP95 → Firing |
| + `simulate_errors` | _…_ | _…_ | _≈ 5%_ | HighErrorRate → Firing |
| `docker stop taskapp-mon` | 0 | – | – | TaskAppDown → Firing after 30 s |

The `for:` clause stops brief spikes from firing alerts (Pending → Firing). The feature flags made it possible to rehearse incidents safely and confirm the alerts work.

📷 _Screenshots: Targets, Graph, Alerts (firing), Grafana normal vs. degraded._

---

## 8. Experiment 6 – Feature flags, load testing and Selenium
**Feature flags.** Four flags resolved from defaults → `flags.json` → `FLAG_*` env vars → an authenticated runtime API. They can be driven from every layer of the toolchain: Terraform variables, the Ansible playbook, and the HTTP API. A change through the API without `X-Admin-Token` is rejected with **401** and logged. Flag state is exported to Prometheus.

**Load testing (Locust).** Weighted user behaviour (list 5 : home 3 : create 2 : invalid 1 : health 1). The expected 400 for invalid input is counted as a success.
| Users | Duration | Requests | RPS | Median (ms) | p95 (ms) | Failures |
|---|---|---|---|---|---|---|
| 10 | 2 m | _…_ | _…_ | _…_ | _…_ | _…_ |
| 50 | 2 m | _…_ | _…_ | _…_ | _…_ | _…_ |
| 100 | 2 m | _…_ | _…_ | _…_ | _…_ | _…_ |
| 50 + latency flag | 2 m | _…_ | _…_ | _…_ | _…_ | _…_ |

_Observation:_ _(e.g. RPS grows linearly until ~N users; after that p95 climbs while RPS flattens, which marks the saturation point of one gunicorn worker.)_

**Selenium (real result).** 7 end-to-end tests in headless Chrome, **7 passed in 146.84 s**:
page load · add item through the form · HTML5 required-field validation · **XSS payload `<img src=x onerror=alert(1)>` rendered as plain text** · banner hidden by default · banner shown when the flag is on · dark mode when the flag is on. A screenshot is saved after each test (`06-testing/screenshots/`), and a JUnit XML report is produced.

📷 _Screenshots: flag API, banner on/off, Locust charts, Locust stats, pytest output._

---

## 9. Conclusions
- **Automation:** Terraform owns *what infrastructure exists* (and how many replicas), and Ansible owns *how each server is configured*. Both are declarative, version-controlled and idempotent.
- **Observability:** metrics answer "*is something wrong and how bad is it?*" (Prometheus/Grafana plus alerts), and logs answer "*what exactly happened?*" (ELK with parsed, searchable fields). Each request has a `request_id`, which links the two.
- **Security:** automated gates in CI found a real vulnerable dependency, and it was fixed and verified in the same day. SAST, SCA, IaC, image scanning and SBOMs together cover code, dependencies, infrastructure and artefacts.
- **Quality:** feature flags separate deployment from release and allow safe chaos testing. Locust finds capacity limits, and Selenium checks the user-facing behaviour, including a security property (XSS).

**Challenges faced:** Ansible ignores `ansible.cfg` in world-writable Windows bind mounts, so the fix was to set `ANSIBLE_CONFIG` explicitly. Windows Application Control blocked Locust's native gevent DLL, so Locust runs in Docker instead. Filebeat's strict permission check failed on bind-mounted config, so it runs with `--strict.perms=false`. Filebeat's `agent` object clashed with grok's `agent` field, so the object is dropped before grok.

## 10. Repository layout
```
app/              TaskApp source, Dockerfile, unit tests
01-ansible/       control + nodes compose, inventory, roles, playbooks
02-terraform/     *.tf, nginx template, tf.ps1 wrapper
03-elk/           ELK compose, Filebeat, Logstash pipeline, Kibana setup, traffic generator
04-devsecops/     local scan script, demo-vulnerable code, reports/
05-monitoring/    Prometheus config + rules, Grafana provisioning + dashboard
06-testing/       Locust, Selenium tests, screenshots, results
07-report/        this report + screenshots/
.github/          DevSecOps workflow, Dependabot
```
