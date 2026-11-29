# Lab 3 – Monitoring, Logging & DevSecOps

An automated, observable and secure workflow built around a small Flask service (**TaskApp**).

| # | Experiment | Folder | Main tools |
|---|---|---|---|
| 1 | Configuration management | [01-ansible](01-ansible/) | Ansible roles, handlers, templates |
| 2 | Scalable IaC | [02-terraform](02-terraform/) | Terraform + Docker provider, `count`, validation |
| 3 | Centralized logging | [03-elk](03-elk/) | Filebeat, Logstash (json/grok), Elasticsearch, Kibana |
| 4 | DevSecOps pipeline | [04-devsecops](04-devsecops/), [.github/workflows](.github/workflows/) | gitleaks, bandit, pip-audit, trivy, SBOM |
| 5 | Monitoring | [05-monitoring](05-monitoring/) | Prometheus, alert rules, Grafana |
| 6 | Feature flags & testing | [06-testing](06-testing/) | Flags API, Locust, Selenium |
| 7 | Report | [07-report/REPORT.md](07-report/REPORT.md) | – |

## Prerequisites
- Docker Desktop (give it ≥ 4 GB RAM for the ELK experiment)
- Python 3.12+ (`python -m venv .venv; .venv\Scripts\pip install -r app\requirements-dev.txt -r 06-testing\requirements.txt`)
- Google Chrome (for Selenium)
- Optional: Terraform (`winget install Hashicorp.Terraform`). Otherwise `02-terraform\tf.ps1` uses a container.

## Quick start
```powershell
pytest -q app/tests                     # unit tests
cd 05-monitoring; docker compose up -d --build   # app :5000, Prometheus :9090, Grafana :3000
```
Each folder's README has the exact commands, the expected output, and the list of screenshots to take.

## Packaging for submission
```powershell
.\scripts\package-submissions.ps1       # one ZIP per experiment in .\submissions\
```
