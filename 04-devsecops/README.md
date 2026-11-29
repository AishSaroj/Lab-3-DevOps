# Experiment 4 – DevSecOps: security in the CI/CD pipeline

**Goal:** shift security left. Every push gets scanned for secrets, insecure code, vulnerable dependencies, IaC misconfigurations and image CVEs, and the build is **blocked** when the gates fail.

Pipeline definition: [`.github/workflows/devsecops.yml`](../.github/workflows/devsecops.yml)

```
push / PR
  ├── secret-scan        gitleaks (full git history)        ┐
  ├── sast-and-test      pytest + bandit  (fail on MEDIUM+) │ security gate
  ├── dependency-scan    pip-audit        (fail on any CVE) │ (all must pass)
  ├── iac-scan           trivy config → SARIF              ┘
  │                                                         ▼
  └────────────────────────────────────────► build-and-scan-image
                                              docker build → trivy image (fail on fixable CRITICAL) → SBOM (CycloneDX)
  vulnerable-demo (non-blocking): runs the same tools on demo-vulnerable/ to show what findings look like
```

## Tools and what they catch
| Type | Tool | Checks |
|---|---|---|
| Secret scanning | gitleaks | API keys, tokens and passwords committed to git |
| SAST | bandit | Insecure Python patterns (shell injection, eval, weak hashes, unsafe YAML/pickle, SQLi) |
| SCA | pip-audit | Known CVEs/PYSEC advisories in pinned dependencies |
| IaC scanning | trivy config | Dockerfile and Terraform misconfigurations |
| Container scanning | trivy image | OS and library CVEs in the built image |
| SBOM | trivy (CycloneDX) | Inventory of every component that ships |
| Dependency updates | Dependabot (`.github/dependabot.yml`) | Weekly PRs for pip, Docker, Actions and Terraform |

## Secure pipeline practices used
- `permissions: contents: read` by default; only the SARIF-upload job gets `security-events: write`
- `persist-credentials: false` on checkout, so the token isn't left on disk for later steps
- Tool versions pinned (`trivy 0.58.1`, `gitleaks v8.21.2`, `bandit 1.8.0`, `pip-audit 2.7.3`). Pinning the GitHub Actions to commit SHAs is the next hardening step.
- `needs:` gate: the image is only built after every scan passes
- `timeout-minutes` and `concurrency` to stop runaway or duplicate runs
- No secrets in code: the app reads `ADMIN_TOKEN` from the environment, and flag changes need it
- Hardened image: slim base, non-root user, `HEALTHCHECK`, no pip cache
- App security headers (CSP, X-Frame-Options, nosniff) and input validation

## Run locally
```powershell
.\04-devsecops\run-local-scans.ps1     # bandit + pip-audit, plus gitleaks/trivy if Docker is running
```
To run it on GitHub, push the repo. The pipeline appears under **Actions → DevSecOps pipeline**.

## Findings recorded (from runs on 29-Nov-2026, saved in `reports/`)
| Scan | Target | Result |
|---|---|---|
| pip-audit | `app/requirements.txt` with **flask 3.1.2** | **1 vulnerability**: PYSEC-2026-2151 (missing `Vary: Cookie` in some session-access paths, so sensitive responses could be cached). Fix: 3.1.3 |
| ↳ remediation | bumped to flask 3.1.3, re-ran tests (8/8 pass) | **No known vulnerabilities found** |
| bandit | `app/` | No issues identified (207 LOC; 2 justified `# nosec B311` for the non-security `random` used in chaos flags) |
| bandit | `demo-vulnerable/` | 9 issues: 2 HIGH (B602 shell=True, B324 MD5), 4 MEDIUM (B506 yaml.load, B301 pickle, B608 SQLi, B307 eval), 3 LOW (B403, B404, B105 hard-coded password) |
| pip-audit | `demo-vulnerable/requirements.txt` | 30 known vulnerabilities across 5 packages (flask 0.12.2, requests 2.19.1, pyyaml 5.3, jinja2 2.10, urllib3 1.24.1) |

Fill in after running with Docker: gitleaks result, trivy config findings, trivy image HIGH/CRITICAL counts.

## Screenshots to capture
1. GitHub Actions run graph (jobs and the gate)
2. A failing run: temporarily set `flask==3.1.2` → dependency-scan goes red, and the build job is skipped
3. The passing run after the fix
4. Local `run-local-scans.ps1` output: bandit demo issues, trivy image table
5. The SBOM artifact in the run summary
