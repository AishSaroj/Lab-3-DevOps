# Experiment 6 – Feature flags, load testing and Selenium automation

## A. Feature flags
Implemented in `app/app.py` (`get_flags()`). Flags are resolved in increasing priority:

`defaults` → `flags.json` → `FLAG_<NAME>` env var → runtime API override

| Flag | Effect | Typical use |
|---|---|---|
| `new_ui_banner` | Shows the "new feature" banner | Dark launch / gradual release |
| `dark_mode` | Switches the UI theme | UI experiment |
| `simulate_latency` | Adds 50–400 ms to API calls | Chaos test of monitoring/alerts |
| `simulate_errors` | 5% of API calls return 500 | Chaos test of logging/alerts |

Ways to toggle a flag (each one is a different stage of the pipeline):
```powershell
# 1. config file (deploy time)            -> app/flags.json
# 2. environment (infra time)             -> Terraform var feature_flags / docker env FLAG_DARK_MODE=true
# 3. config management                     -> ansible-playbook playbooks/toggle-flag.yml -e flag=dark_mode -e enabled=true
# 4. runtime API (no redeploy, auth required)
$h = @{ "X-Admin-Token" = "change-me-lab-token" }
Invoke-RestMethod http://localhost:5000/api/flags
Invoke-RestMethod -Method Put http://localhost:5000/api/flags/new_ui_banner -Headers $h -ContentType application/json -Body '{"enabled":true}'
```
Changing a flag without the token returns **401**, and the attempt is logged (visible in Kibana). The state of every flag is exported as the Prometheus metric `feature_flag_enabled{flag=...}` and shown on the Grafana dashboard.

## B. Load testing (Locust)
> Used in this lab: `.\06-testing\run-load.ps1 -Users 50 -Duration 60s -Name u50` runs a headless Locust container on the monitoring network. The image `lab3-locust:2.32.4` is built with `pip install locust==2.32.4` on `python:3.12-slim`; `-Image locustio/locust:2.32.4` works too. Results are in `results/*.csv` and `*-report.html`.

`locust/locustfile.py` simulates a realistic mix: 5× list items, 3× home page, 2× create item, 1× invalid create (expects 400), 1× health.

```powershell
# Option 1 – Docker (works everywhere)
cd 06-testing
docker compose up -d --build          # open http://localhost:8089 → users 50, spawn rate 5
# headless run that writes CSV + HTML:
docker compose run --rm locust -f /mnt/locust/locustfile.py --host http://taskapp:5000 `
    --headless -u 50 -r 5 -t 2m --csv /mnt/results/run --html /mnt/results/locust-report.html

# Option 2 – native
pip install -r requirements.txt
locust -f locust/locustfile.py --headless -u 50 -r 5 -t 2m --host http://localhost:5000 --csv results/run --html results/locust-report.html
```
Suggested experiment: run 3 times (10, 50, 100 users), then once with `simulate_latency` on, and record the results in the table in the report.

## C. Selenium automated browser tests
`selenium/test_ui.py` has 7 end-to-end tests: page load, adding an item through the form, HTML5 validation, an XSS payload rendered as text, and the banner and dark-mode flags turned on through the API. `conftest.py` saves a screenshot after every test to `screenshots/`.

```powershell
# app must be running on :5000 with ADMIN_TOKEN=change-me-lab-token (e.g. the compose above)
pip install -r 06-testing/requirements.txt
pytest -v 06-testing/selenium --junitxml=06-testing/results/selenium.xml
# watch the browser:   $env:HEADLESS="0"; pytest -v 06-testing/selenium
# remote grid:         docker run -d -p 4444:4444 --shm-size=2g selenium/standalone-chrome
#                      $env:SELENIUM_REMOTE_URL="http://localhost:4444/wd/hub"; $env:APP_URL="http://host.docker.internal:5000"
```

### Result recorded (29-Nov-2026, local Chrome, headless)
```
test_home_page_loads PASSED
test_add_item_via_form PASSED
test_empty_item_is_rejected_by_browser_validation PASSED
test_xss_payload_is_rendered_as_text PASSED
test_feature_flag_banner_off_by_default PASSED
test_feature_flag_banner_on PASSED
test_feature_flag_dark_mode PASSED
7 passed in 146.84s
```
Screenshots: `screenshots/*.png`; JUnit report: `results/selenium.xml`.

## Screenshots to capture
1. `GET /api/flags` before and after a toggle, and the 401 without the token
2. The UI with the banner on and off, and with dark mode (auto-saved by Selenium)
3. The Locust web UI charts (RPS, response times, users)
4. The Locust HTML report / statistics table
5. The pytest output with 7 passed
