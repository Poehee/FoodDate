# FoodDate
Keeping track of portions of food in freezers

FoodDate records what is in your freezers, where it is and when to eat it by.
See [PLAN.md](PLAN.md) for the design and milestones.

## Running at home

FoodDate runs in Docker on one computer and is reachable only by your household, over a private
[Tailscale](https://tailscale.com) network. Nothing is opened to the internet.

### One-time setup

1. **Tailscale account and phones:** create a Tailscale account and install the Tailscale app on
   each household phone, signed in to that account.
2. **HTTPS:** in the [admin console](https://login.tailscale.com/admin/dns), turn on MagicDNS and
   HTTPS certificates. Note your tailnet name, shown there as something like `tail1234.ts.net`.
3. **Secrets:** create `.env` with random secrets, if you haven't yet:

   ```bash
   uv run python scripts/create_env.py
   ```

4. **Address and auth key:** in `.env`, set:
   - `FOODDATE_HOST=fooddate.<your tailnet name>`, for example `fooddate.tail1234.ts.net`
   - `TS_AUTHKEY=` an auth key from the admin console under Settings, Keys. Choose a one-off key,
     not ephemeral. It's only used once to join; afterwards you can remove it from `.env`.
     Without a key the container shows a sign-in link in its log, but replaces it with a new one
     every minute, so use a key.
5. **Start it:**

   ```bash
   docker compose --profile production up -d --build
   ```

6. **Household password:**

   ```bash
   docker compose exec web python manage.py household_password
   ```

7. **Key expiry:** in the admin console under Machines, find `fooddate` and turn off key expiry,
   so it doesn't drop off your network after six months.
8. **Open it:** on a phone with Tailscale on, open `https://fooddate.<your tailnet name>`. Use
   "Add to Home Screen" to open it like an app.
9. **Keep it running:** let Docker Desktop start when you sign in, and keep the computer from
   sleeping while it's on power.

### Updating

```bash
git pull
docker compose --profile production up -d --build
```

Database changes are applied when the app starts.

### Backups

A backup is made when FoodDate starts and then every 24 hours, into `FoodDate backups` in your
home folder. Set `BACKUP_DIR` in `.env` to use another folder. Backups older than 30 days are
removed. Keep a copy off this computer as well, for example with Time Machine.

To check a backup without touching your data, restore it into a separate database:

```bash
scripts/restore.sh "$HOME/FoodDate backups/<file>.dump" fooddate_check
```

To replace all current data with a backup (it asks you to confirm and stops the app meanwhile):

```bash
scripts/restore.sh "$HOME/FoodDate backups/<file>.dump"
```

### If a phone is lost

Remove it under Machines in the Tailscale admin console, then set a new household password.

## Development

Requires [uv](https://docs.astral.sh/uv/) and Docker. The dev server uses its own database,
`fooddate_dev`, on port 8001, so it never touches the data at home.

```bash
uv sync
uv run python scripts/create_env.py
docker compose up -d --wait
uv run python manage.py migrate
uv run python manage.py household_password
uv run python manage.py runserver 127.0.0.1:8001
```

Open <http://127.0.0.1:8001>. `/health/` reports whether the database is reachable.

PostgreSQL listens on port 5433, on localhost only. Its data is kept in the Docker volume
`fooddate_data`. `docker compose down` keeps that data; `docker compose down -v` deletes it,
including the data at home.

## Checks

```bash
uv run ruff check .
uv run ruff format --check .
uv run python manage.py makemigrations --check --dry-run
uv run pytest
```

## Contributing

Changes to `main` go through a pull request with a passing `test` check.
Never commit `.env`, database dumps or real inventory data.
