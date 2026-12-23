# Money Mentor

**Money Mentor** (рус. «Финансовый наставник») is a lightweight personal finance
guardian web app (PWA). Instead of tracking every coffee, it answers one vital
question every day:

> *Can my balance survive the next scheduled payment — and the payments after that?*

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
- **Forecast.** The app averages your income history per day-of-month over the
  last 3 months and projects your balance for the upcoming period (1–4 weeks,
  configurable, default 2). Every upcoming payment is colored green / yellow /
  red, and a dashboard-style gauge (180° needle, like a manometer) shows the
  overall health of your finances.
- **No calendar lock-in.** The app does not care about months or quarters —
  only about your current balance and what the next days will do to it.

## Features

| Area | Details |
|---|---|
| Multi-user | Login + password, first registered user becomes admin, further sign-ups via invite codes |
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

Open http://127.0.0.1:8001 — the first registered user becomes the admin.

## Management CLI

```bash
python -m app.manage init-db        # create database, apply migrations
python -m app.manage list-users
python -m app.manage create-invite  # invite code for a new user (admin required)
python -m app.manage reset-password <login>   # revoke sessions too
```

## Production deployment (VPS)

```bash
git clone git@github.com:ReVadim/money-mentor.git
cd money-mentor
cp .env.example .env        # set domain, timezone and secrets

docker compose up -d        # app + nginx + certbot (HTTPS)
```

- nginx serves the app and terminates TLS (certificates issued/renewed by certbot)
- SQLite data lives in a mounted `data/` volume — back it up regularly
- The container restarts automatically and catches up on missed 00:01 debits

## License

Distributed under the [MIT License](LICENSE) — free to use, modify and
redistribute with attribution to the author.
