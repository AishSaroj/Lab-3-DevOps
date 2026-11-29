"""Build submission PDFs from 07-report/REPORT.md using headless Chrome.

Creates submissions/pdf/Task<N>-*.pdf (one per experiment: report section + screenshots +
key configuration files) and Lab3-Full-Report.pdf.
usage: python scripts/build_pdfs.py
"""
import html
import pathlib
import re
import subprocess

import markdown

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPORT = ROOT / "07-report" / "REPORT.md"
OUT = ROOT / "submissions" / "pdf"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

TASKS = [
    ("Task1-Ansible-Configuration", "3. Experiment 1",
     ["01-ansible/inventory.ini", "01-ansible/group_vars/webservers.yml", "01-ansible/playbooks/site.yml",
      "01-ansible/roles/common/tasks/main.yml", "01-ansible/roles/webapp/tasks/main.yml",
      "01-ansible/roles/nginx/tasks/main.yml", "01-ansible/playbooks/toggle-flag.yml"]),
    ("Task2-Terraform-IaC", "4. Experiment 2",
     ["02-terraform/versions.tf", "02-terraform/variables.tf", "02-terraform/main.tf",
      "02-terraform/outputs.tf", "02-terraform/templates/nginx.conf.tftpl"]),
    ("Task3-ELK-Centralized-Logging", "5. Experiment 3",
     ["03-elk/docker-compose.yml", "03-elk/filebeat/filebeat.yml", "03-elk/logstash/pipeline/logstash.conf"]),
    ("Task4-DevSecOps-Pipeline", "6. Experiment 4",
     [".github/workflows/devsecops.yml", ".github/dependabot.yml", "app/Dockerfile"]),
    ("Task5-Prometheus-Grafana-Monitoring", "7. Experiment 5",
     ["05-monitoring/docker-compose.yml", "05-monitoring/prometheus/prometheus.yml",
      "05-monitoring/prometheus/alert-rules.yml"]),
    ("Task6-FeatureFlags-Load-Selenium", "8. Experiment 6",
     ["app/flags.json", "06-testing/locust/locustfile.py", "06-testing/selenium/test_ui.py"]),
]

CSS = """
@page { size: A4; margin: 14mm 12mm; }
body { font-family: 'Segoe UI', Arial, sans-serif; font-size: 10.5pt; line-height: 1.45; color: #1a1a1a; }
h1 { font-size: 20pt; border-bottom: 3px solid #2b6cb0; padding-bottom: 4px; }
h2 { font-size: 15pt; color: #2b6cb0; margin-top: 18px; border-bottom: 1px solid #cbd5e0; }
h3 { font-size: 12pt; margin-top: 14px; }
table { border-collapse: collapse; width: 100%; margin: 8px 0; font-size: 9.5pt; }
th, td { border: 1px solid #cbd5e0; padding: 4px 6px; text-align: left; vertical-align: top; }
th { background: #edf2f7; }
code { font-family: Consolas, monospace; font-size: 9pt; background: #f1f1f1; padding: 0 2px; }
pre { background: #f7f7f7; border: 1px solid #ddd; padding: 8px; font-size: 8pt; white-space: pre-wrap;
      word-break: break-word; page-break-inside: auto; }
pre code { background: none; }
img { max-width: 100%; border: 1px solid #ccc; margin: 6px 0; page-break-inside: avoid; display: block; }
.cover { margin-bottom: 14px; }
.file { page-break-before: auto; }
"""


def md_to_html(md_text):
    return markdown.markdown(md_text, extensions=["tables", "fenced_code"])


def sections(md_text):
    parts = re.split(r"(?m)^## ", md_text)
    head = parts[0]
    return head, {p.split("\n", 1)[0].strip(): "## " + p for p in parts[1:]}


def render(name, title, body_html):
    page = OUT / f"{name}.html"
    page.write_text(f"<!doctype html><html><head><meta charset='utf-8'><title>{html.escape(title)}</title>"
                    f"<base href='{(ROOT / '07-report').as_uri()}/'><style>{CSS}</style></head>"
                    f"<body>{body_html}</body></html>", encoding="utf-8")
    pdf = OUT / f"{name}.pdf"
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf}", page.as_uri()], check=True, capture_output=True, timeout=180)
    page.unlink()
    print(f"{pdf.name}: {pdf.stat().st_size / 1024:.0f} KB")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    text = REPORT.read_text(encoding="utf-8")
    head, secs = sections(text)
    cover = md_to_html(head)
    arch = secs.get("2. Architecture", "")
    for name, key, files in TASKS:
        sec = next(v for k, v in secs.items() if k.startswith(key))
        body = f"<div class='cover'>{cover}</div>" + md_to_html(sec)
        body += "<h2>Configuration files</h2>"
        for f in files:
            content = (ROOT / f).read_text(encoding="utf-8")
            body += f"<div class='file'><h3>{html.escape(f)}</h3><pre><code>{html.escape(content)}</code></pre></div>"
        render(name, name, body)
    render("Task7-Lab3-Full-Report", "Lab 3 Report", md_to_html(text))
    _ = arch


if __name__ == "__main__":
    main()
