# Money Mentor

**Money Mentor** (рус. «Финансовый наставник») is a lightweight personal finance
guardian web app (PWA). Instead of tracking every coffee, it answers one vital
question every day:

> *Can my balance survive the next scheduled payment — and the payments after that?*

## Live demo

A public demo instance runs at **http://87.120.84.112/** — press **“Try the
demo”** on the login screen to explore a seeded account (fixed payments, auto
income, 3 months of history). Demo data is wiped and re-seeded hourly by cron:

```cron
0 * * * * cd /opt/money-mentor && docker compose exec -T app python -m app.manage reset-demo
```

Destructive actions (password change, data erase, account deletion) are
disabled for the demo account.

## How it works

- **Fixed monthly obligations.** You register recurring payments (loans,
  subscriptions, memberships) as `day-of-month + amount`. Payments falling on
  days 29–31 automatically clamp to the last day of shorter months.
- **Automatic debits.** Every fixed payment is debited from the balance at
  **00:01** local time, so the balance always reflects reality.
- **Income tracking with sources.** Add income via a calculator-style screen
  and tag its source (bank card / Yandex services) — sources feed the forecast.
- **Traffic-light balance.** The balance color shows whether the next payment
  is safe: green when covered, and a smooth green→red gradient (10% steps of
  the shortfall) when it is not. Negative balance darkens the screen with a
  red frame — debt is impossible to miss.
- **Forecast.** The app projects your balance day by day from the actual
  balance: scheduled auto income is counted on its dates, and manual top-up
  history is averaged per day-of-month over the last 3 months. The period is
  configurable: 1 week, 2 weeks, 3 weeks or 1 month (default: 2 weeks). Every
  upcoming payment is colored green / yellow / red, uncovered payments show
  the missing top-up amount, and a dashboard-style gauge (180° needle, like a
  manometer) shows the overall health of your finances.
- **No calendar lock-in.** The app does not care about months or quarters —
  only about your current balance and what the next days will do to it.

## Features

| Area | Details |
|---|---|
| Multi-user | Login + password; open registration with email confirmation (6-digit code, 15 min TTL, rate-limited) or admin invite codes; admin accounts are created via CLI |
| Sessions | Persistent until explicit logout (survive server/browser restarts) |
| i18n | Russian and English UI |
| PWA | Mobile-first (720×1576), installable on a phone home screen |
| Help | Built-in reference screen explaining colors, forecast and workflow |

## Tech stack

- **Backend:** Python 3.12, FastAPI
- **Database:** SQLite (WAL mode)
- **Frontend:** Jinja2 templates, vanilla JS/CSS
- **Tests:** pytest + httpx
- **Deployment:** Docker Compose (app + nginx + certbot HTTPS) on any VPS

## Getting started (local development)

```bash
git clone git@github.com:ReVadim/money-mentor.git
cd money-mentor

python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env        # then edit settings if needed

uvicorn app.main:app --reload
```

Open http://127.0.0.1:8001 — registration is open: enter login, email and
password, then confirm the 6-digit code sent by email (configure `SMTP_*` in
`.env`; a Gmail account with an
[app password](https://myaccount.google.com/apppasswords) works out of the
box). Alternatively skip the email by using an invite code. Create the
administrator account from the CLI:

```bash
python -m app.manage create-admin <login> --password <secret> [--email you@example.com]
```

## Management CLI

```bash
python -m app.manage init-db        # create database, apply migrations
python -m app.manage list-users
python -m app.manage create-admin <login> [--password ...] [--email ...]
python -m app.manage create-invite  # optional invite code (admin required)
python -m app.manage reset-password <login>   # revoke sessions too
python -m app.manage reset-demo     # wipe and re-seed the demo account
```

## Production deployment (VPS)

Requirements: a VPS with Docker, ports **80** (HTTP) and **8443** (HTTPS) free.
HTTPS lives on 8443 rather than 443 because many VPS boxes keep 443 busy with
other services; change `HTTPS_PORT` in `.env` if yours is free.

### 1. Start (HTTP, no domain needed)

```bash
git clone https://github.com/ReVadim/money-mentor.git
cd money-mentor

cp .env.example .env
# generate a secret: python3 -c 'import secrets; print(secrets.token_hex(32))'
# put it into APP_SECRET_KEY in .env

docker compose up -d --build
```

Open `http://<vps-ip>/` — registration is open (email confirmation via the
`SMTP_*` settings in `.env`), invite codes remain available in the admin
panel. Create your own administrator before going public:

```bash
docker compose exec app python -m app.manage create-admin <login> --password <secret>
```

A demo account (login screen button, `APP_DEMO_LOGIN`/`APP_DEMO_PASSWORD` in
`.env`) can be reset any time with
`docker compose exec app python -m app.manage reset-demo`.

### 2. Add HTTPS once you have a domain

Point an A record of your domain to the VPS IP. Certificate issuance needs
nginx serving the ACME webroot on :80, so switch in two steps.

Step 1 — in `.env` set `DOMAIN` and run certbot alongside the HTTP nginx:

```env
DOMAIN=money.example.com
COMPOSE_PROFILES=tls
NGINX_CONF=http
```

```bash
docker compose up -d
docker compose run --rm certbot \
    certonly --webroot -w /var/www/certbot -d $DOMAIN \
    --agree-tos -m you@example.com --no-eff-email
```

Step 2 — flip nginx to TLS and enable secure cookies in `.env`:

```env
NGINX_CONF=tls
APP_COOKIE_SECURE=1
```

```bash
docker compose up -d
```

- HTTP redirects to `https://<domain>:8443`
- certbot renews every 12 h, nginx reloads certificates every 6 h

### 3. Backups

The SQLite database lives in the mounted `data/` folder. The app ships a
safe (online, via the SQLite backup API) backup command that keeps the last
14 copies in `data/backups/`:

```bash
./deploy/backup.sh          # = docker compose exec -T app python -m app.manage backup
```

Run it nightly from cron on the host:

```cron
0 3 * * * cd /opt/money-mentor && ./deploy/backup.sh >> data/backups/backup.log 2>&1
```

### 4. Updates

```bash
git pull
docker compose up -d --build
```

On start the app applies pending migrations and catches up on missed 00:01
debits and auto income (up to 40 days back).

## License

Distributed under the [MIT License](LICENSE) — free to use, modify and
redistribute with attribution to the author.
