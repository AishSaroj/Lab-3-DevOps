# Experiment 3 – Centralized logging with the ELK stack

**Goal:** collect logs from several sources, parse them into fields, store them centrally, and search and visualize them in Kibana.

## Pipeline
```
TaskApp (JSON logs) ─┐                     ┌─ json filter + date
                     ├─► Filebeat ─► Logstash ┤                    ─► Elasticsearch ─► Kibana
nginx (combined log) ┘   (shipper)  :5044  └─ grok + date + useragent   taskapp-*      :5601
```
| Component | Config | Role |
|---|---|---|
| Filebeat | `filebeat/filebeat.yml` | Tails both log files and tags each line with `log_type` |
| Logstash | `logstash/pipeline/logstash.conf` | **Parsing**: JSON decode for app logs, `grok %{COMBINEDAPACHELOG}` for nginx, timestamp normalisation, type conversion, `alert` tag on errors/5xx |
| Elasticsearch | compose | Stores daily indices `taskapp-app-YYYY.MM.dd` and `taskapp-nginx_access-YYYY.MM.dd` |
| Kibana | `setup-kibana.ps1` | Creates the data views, used for Discover, Lens visualizations and a dashboard |

The app runs with `simulate_errors` and `simulate_latency` turned on, so the logs include ERROR events and a realistic spread of latencies.

## Run it
```powershell
cd 03-elk
docker compose up -d --build          # first start takes 1–3 min
docker compose ps
curl.exe http://localhost:9200        # ES is up
.\generate-traffic.ps1 -Count 500     # create log data
.\setup-kibana.ps1                    # data views + list of indices
```

## In Kibana (http://localhost:5601)
1. **Discover** → data view *TaskApp application logs*. Try these KQL queries:
   - `log_level : "ERROR"`
   - `app.status >= 400 and app.endpoint : "/api/items"`
   - `app.duration_ms > 300`
   - `tags : "alert"`
2. **Discover** → *TaskApp nginx access logs*. Check that grok produced the fields `clientip`, `verb`, `request`, `response`, `bytes`, `ua.name`.
3. **Visualize (Lens)**, then save each one to a dashboard named **TaskApp Logs**:
   - Bar chart: count of records over `@timestamp`, broken down by `log_level`
   - Donut: `response` (nginx status codes)
   - Line chart: average `app.duration_ms` over time
   - Table: top `app.endpoint` values by count

## Screenshots to capture
1. `docker compose ps` (6 containers running)
2. `_cat/indices` output showing the taskapp indices
3. Discover with an expanded JSON log document showing the parsed fields
4. Discover on nginx logs showing the grok-extracted fields
5. KQL filter `log_level : "ERROR"`
6. The **TaskApp Logs** dashboard

Clean up: `docker compose down -v`
