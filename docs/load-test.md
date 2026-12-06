# LinkPulse Redirect Load Test (`locustfile.py`)

## Overview

[backend/locustfile.py](../backend/locustfile.py) defines a Locust user (`RedirectUser`) that exercises the public redirect endpoint `GET /{short_code}` with `allow_redirects=False` and expects HTTP `302` responses.

## How to Run

1. Start the full LinkPulse stack (PostgreSQL, Redis, FastAPI backend):
   ```bash
   docker compose up -d --build
   ```
2. Install Locust in a Python 3.12 virtual environment:
   ```bash
   pip install locust
   ```
3. Run a headless benchmark (adjust `RATE_LIMIT_REQUESTS_PER_MINUTE` high enough for load testing):
   ```bash
   cd backend
   locust -f locustfile.py --headless -u 50 -r 10 -t 30s --host http://localhost:8000
   ```
   Optionally target a pre-created short code:
   ```bash
   TARGET_SHORT_CODE=aB91xKz locust -f locustfile.py --headless -u 50 -r 10 -t 30s --host http://localhost:8000
   ```

## Execution Status on Build Host

- **Command attempted**: `locust --version`
- **Result**: Not executed — Python, `locust`, and Docker are not installed in the Windows build environment (`CommandNotFoundException`), and no live backend instance is running here.
- **Measurements**: No synthetic or estimated RPS/latency numbers are recorded here; populate this section with actual `locust` output after running against your local Docker Compose or staging environment.
