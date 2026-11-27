# Deploying SupplyShield

SupplyShield has three parts: **MySQL**, the **FastAPI backend** (`api/`) and the static
**React frontend** (`frontend/`). The frontend talks to the backend over HTTPS; the backend
talks to MySQL. Writes (create/update/delete) are now possible, so lock the API down first.

## 1. Option A: Docker Compose (one machine / VPS)

```bash
cp .env.example .env
# edit .env: set DB_PASSWORD, SUPPLYSHIELD_API_KEY (long random value),
# PUBLIC_API_URL (the browser-visible API URL) and CORS_ORIGINS (the browser-visible web URL)
docker compose up --build
```
- Web UI: http://localhost:8080  ·  API docs: http://localhost:8000/docs
- MySQL data lives in the `dbdata` volume. `database_setup.sql` runs automatically on the
  first start of an empty volume (non-destructive; creates tables and synthetic demo rows).
- `PUBLIC_API_URL` is baked into the frontend at build time: rebuild (`docker compose build web`)
  after changing it.
- Put a reverse proxy (Caddy, nginx, Traefik) in front for HTTPS before exposing ports 8000/8080.

> The compose file was validated with `docker compose config`, but the images were not built in
> the authoring environment (no Docker daemon). Run the command above once to confirm on your host.

## 2. Option B: hosted services

| Piece | Suggested hosts | Notes |
|---|---|---|
| MySQL | Railway, Aiven, AWS RDS, Google Cloud SQL | Run `database_setup.sql` once. Use a dedicated app user, not `root`. |
| Backend | Render, Railway, Fly.io (Dockerfile) | Start command is in the `Dockerfile`; it honours `$PORT`. |
| Frontend | Netlify, Vercel, Cloudflare Pages, Render Static | Build: `npm run build`, publish `frontend/dist`. SPA fallback to `index.html`. |

Backend environment variables:

| Variable | Purpose |
|---|---|
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | Hosted MySQL connection |
| `DB_SSL_CA` or `DB_SSL=true` | TLS to the database (most providers require it) |
| `SUPPLYSHIELD_API_KEY` | **Required for public deployment.** Writes need header `X-API-Key` |
| `CORS_ORIGINS` | Comma-separated frontend origins, e.g. `https://supplyshield.example.com` |

Frontend build variable: `VITE_API_BASE_URL=https://your-api.example.com` (set before `npm run build`).

## 3. Verify after deploying
1. `GET https://<api>/api/health` returns `{"status":"connected", ...}`.
2. Open the site; the sidebar shows "Database connected" and the Overview loads.
3. Try adding a supplier: the UI asks for the API key, then the record appears; delete it again.
4. `POST` without the key returns `401`.

## 4. Security checklist
- [ ] HTTPS everywhere (frontend, API, database TLS).
- [ ] `SUPPLYSHIELD_API_KEY` set; `.env` and the key never committed.
- [ ] Dedicated least-privilege MySQL user (`SELECT, INSERT, UPDATE, DELETE` on `supplyshield.*`).
- [ ] Automated database backups and a tested restore.
- [ ] Rate limiting at the proxy/CDN; request logging and uptime monitoring.
- [ ] For more than a small trusted team, replace the shared API key with per-user login (OIDC/JWT).
- [ ] Replace the synthetic demo rows with real, permissioned data, and do **not** use the ML
      prototype for operational decisions (see the validation report).
