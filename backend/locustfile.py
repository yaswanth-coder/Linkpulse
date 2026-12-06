"""Locust load test targeting the public redirect endpoint (GET /{short_code})."""

import os

from locust import HttpUser, between, task


class RedirectUser(HttpUser):
    """Simulates high-volume redirect traffic against LinkPulse."""

    wait_time = between(0.1, 0.5)
    short_code: str = ""

    def on_start(self) -> None:
        configured = os.getenv("TARGET_SHORT_CODE", "").strip()
        if configured:
            self.short_code = configured
            return

        resp = self.client.post(
            "/api/v1/urls",
            json={"original_url": "https://example.com/load-test-target"},
            name="POST /api/v1/urls (setup)",
        )
        if resp.status_code == 201:
            self.short_code = resp.json()["short_code"]

    @task
    def redirect_short_link(self) -> None:
        if not self.short_code:
            return
        with self.client.get(
            f"/{self.short_code}",
            name="GET /{short_code}",
            allow_redirects=False,
            catch_response=True,
        ) as resp:
            if resp.status_code == 302:
                resp.success()
            elif resp.status_code == 429:
                resp.failure("Rate limited (429)")
            else:
                resp.failure(f"Unexpected status {resp.status_code}")
