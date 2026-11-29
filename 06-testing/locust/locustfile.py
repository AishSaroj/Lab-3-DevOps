"""Load test for TaskApp.

Headless example (50 users, spawn 5/s, 2 minutes, CSV + HTML report):
  locust -f locust/locustfile.py --headless -u 50 -r 5 -t 2m \
         --host http://localhost:5000 --csv results/run --html results/report.html
"""
import random

from locust import HttpUser, between, task


class TaskAppUser(HttpUser):
    wait_time = between(0.5, 2)

    @task(5)
    def list_items(self):
        self.client.get("/api/items", name="GET /api/items")

    @task(3)
    def home_page(self):
        self.client.get("/", name="GET /")

    @task(2)
    def create_item(self):
        self.client.post("/api/items", json={"name": f"load-{random.randint(1, 10_000)}"},  # nosec B311
                         name="POST /api/items")

    @task(1)
    def invalid_item(self):
        # expected 400 - mark as success so only unexpected failures count
        with self.client.post("/api/items", json={"name": ""}, name="POST /api/items (invalid)",
                              catch_response=True) as r:
            if r.status_code == 400:
                r.success()
            else:
                r.failure(f"expected 400, got {r.status_code}")

    @task(1)
    def health(self):
        self.client.get("/health", name="GET /health")
