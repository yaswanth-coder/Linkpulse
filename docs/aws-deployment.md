# Deploying LinkPulse on AWS EC2 + RDS MySQL

This guide covers deploying **LinkPulse** on a single AWS EC2 instance using Docker Compose (`docker-compose.prod.yml`), with **Amazon RDS for MySQL 8.0** as the managed database, an internal **Redis** container, and **Nginx + Let's Encrypt** terminating HTTPS in front of `127.0.0.1:3000` and `127.0.0.1:8000`.

---

## Architecture

```text
Internet (HTTPS 443)
   │
   ▼
EC2 Host: Nginx + Certbot TLS
   ├── app.yourdomain.com  ──▶  127.0.0.1:3000 (frontend container)
   └── api.yourdomain.com  ──▶  127.0.0.1:8000 (backend container: Gunicorn + Uvicorn)
                                      │
                    ┌─────────────────┴─────────────────┐
                    ▼                                   ▼
         redis container (internal)          Amazon RDS MySQL 8.0
         no published host port              VPC Security Group -> port 3306
```

- **Backend**: `gunicorn` with `uvicorn.workers.UvicornWorker`, bound only to `127.0.0.1:8000`, trusting reverse-proxy headers (`X-Forwarded-For`, `X-Forwarded-Proto`) and enforcing `Secure` HttpOnly cookies in production.
- **Frontend**: Next.js standalone production image built with `NEXT_PUBLIC_API_URL`, bound only to `127.0.0.1:3000`.
- **Redis**: `redis:7-alpine` with AOF persistence on the private Compose network (no host port published).
- **MySQL**: Managed externally on **AWS RDS MySQL 8.0** (no MySQL container in `docker-compose.prod.yml`).

---

## 1. Provision Amazon RDS MySQL 8.0

1. In the AWS Console, create an **RDS MySQL 8.0** instance in the same VPC as your EC2 instance.
   - Disable **Public access** so the database is reachable only inside the VPC.
   - Enable automated backups (7+ days retention).
2. Create an RDS Security Group allowing inbound **TCP port 3306** **only** from the EC2 instance's Security Group (never `0.0.0.0/0`).
3. Connect from EC2 (or a VPC bastion) using the RDS master user and create the `linkpulse` database and least-privilege application user:

```sql
CREATE DATABASE IF NOT EXISTS linkpulse
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE USER 'linkpulse_app'@'%' IDENTIFIED BY 'REPLACE_WITH_STRONG_RDS_PASSWORD';
GRANT ALL PRIVILEGES ON linkpulse.* TO 'linkpulse_app'@'%';
FLUSH PRIVILEGES;
```

---

## 2. Prepare the EC2 Instance

1. Launch an Ubuntu 24.04 LTS EC2 instance (recommended minimum: `t3.small` or `t3.medium`, 20+ GB gp3 EBS).
2. Configure the EC2 Security Group:
   - Allow **HTTP (80)** and **HTTPS (443)** from `0.0.0.0/0`
   - Allow **SSH (22)** from your IP only
   - Leave ports `3000`, `6379`, and `8000` closed externally (`docker-compose.prod.yml` already binds `8000` and `3000` strictly to `127.0.0.1`, and does not publish Redis).
3. Point DNS `A` records to your EC2 Elastic IP:
   - `app.yourdomain.com` -> EC2 IP
   - `api.yourdomain.com` -> EC2 IP (also used as `SHORT_DOMAIN` unless using a separate short domain)
4. Install Docker, Docker Compose plugin, Nginx, and Certbot on EC2:

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl git nginx certbot python3-certbot-nginx

# Install Docker Engine + Compose plugin
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"
newgrp docker

docker --version
docker compose version
```

---

## 3. Configure Environment Files

Clone the repository onto the EC2 instance and create production env files from the templates (**never commit `.env.production` files to Git**):

```bash
git clone <your-repo-url> linkpulse
cd linkpulse

cp backend/.env.production.example backend/.env.production
cp frontend/.env.production.example frontend/.env.production
chmod 600 backend/.env.production frontend/.env.production
```

Generate a cryptographically random `SECRET_KEY`:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

Edit `backend/.env.production`:
- `APP_ENV=production`
- `DATABASE_URL=mysql+pymysql://linkpulse_app:<RDS_PASSWORD>@<RDS_ENDPOINT>:3306/linkpulse`
- `REDIS_URL=redis://redis:6379/0`
- `SECRET_KEY=<64-char-hex-secret>`
- `SHORT_DOMAIN=https://api.yourdomain.com`
- `FRONTEND_URL=https://app.yourdomain.com`
- `CORS_ORIGINS=https://app.yourdomain.com`
- `COOKIE_SECURE=true` (enforced automatically whenever `APP_ENV=production`)
- `TRUST_PROXY_HEADERS=true` (enabled by default in production; `TRUSTED_PROXY_IPS=127.0.0.1,::1,172.16.0.0/12` trusts the local EC2 Nginx proxy and Docker bridge gateway)

Edit `frontend/.env.production`:
- `NEXT_PUBLIC_API_URL=https://api.yourdomain.com`

> **Cookie note:** Using subdomains of the same root domain (e.g., `app.yourdomain.com` and `api.yourdomain.com`) works cleanly with `COOKIE_SAMESITE=lax` and `COOKIE_SECURE=true` over HTTPS. If the frontend and API live on completely different registrable domains, set `COOKIE_SAMESITE=none` (still requiring HTTPS + `COOKIE_SECURE=true`).

---

## 4. Configure Nginx Reverse Proxy & HTTPS

Create `/etc/nginx/sites-available/linkpulse`:

```nginx
server {
    listen 80;
    server_name app.yourdomain.com;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}

server {
    listen 80;
    server_name api.yourdomain.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Enable the site, test Nginx, and issue Let's Encrypt TLS certificates:

```bash
sudo ln -s /etc/nginx/sites-available/linkpulse /etc/nginx/sites-enabled/linkpulse
sudo nginx -t
sudo systemctl reload nginx

sudo certbot --nginx -d app.yourdomain.com -d api.yourdomain.com
```

Certbot automatically configures HTTPS (`443`), redirects HTTP to HTTPS, and installs a systemd renewal timer.

---

## 5. Build, Migrate & Start Containers

Because `NEXT_PUBLIC_API_URL` is embedded during the Next.js production build, pass `--env-file ./frontend/.env.production` when building/starting:

```bash
docker compose -f docker-compose.prod.yml --env-file ./frontend/.env.production up -d --build
```

Startup sequence:
1. `redis` starts and passes `redis-cli ping`.
2. `backend` runs `alembic upgrade head` against AWS RDS MySQL, starts Gunicorn (`uvicorn.workers.UvicornWorker`), and passes `/health`.
3. `frontend` starts the Next.js standalone production server after `backend` reports healthy.

---

## 6. Verify Deployment

```bash
# 1. All 3 containers should show Up (healthy)
docker compose -f docker-compose.prod.yml ps

# 2. Verify host port bindings (8000 and 3000 on 127.0.0.1 only; no 6379)
ss -tlnp | grep -E '3000|8000|6379'

# 3. Verify backend health internally and via HTTPS
curl -i http://127.0.0.1:8000/health
curl -i https://api.yourdomain.com/health

# 4. Inspect logs if anything fails
docker compose -f docker-compose.prod.yml logs --tail=100 backend
docker compose -f docker-compose.prod.yml logs --tail=100 frontend
```

---

## 7. Updating & Maintenance

Pull new commits and rebuild cleanly:

```bash
cd linkpulse
git pull
docker compose -f docker-compose.prod.yml --env-file ./frontend/.env.production up -d --build
```

Log rotation (`json-file`, `max-size: 10m`, `max-file: 5`) is preconfigured on every service in `docker-compose.prod.yml`, preventing container logs from filling the EC2 root volume.
