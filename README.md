# AlphaESS Google Home Bridge

A FastAPI bridge with encrypted local credential storage, an OpenAPI telemetry adapter,
a mobile-friendly dashboard, and Google Home Cloud-to-Cloud account-linking/webhook routes.

## Current safety and compatibility scope

- **Live monitoring:** reads `soc`, `pbat`, `ppv`, `pgrid`, and `pload` through the
  `alphaessopenapi` Python SDK.
- **Google Home:** implements `/auth`, `/token`, and `/smarthome` SYNC/QUERY scaffolding.
- **Controls:** intentionally disabled. This build does not reverse-engineer or call
  undocumented AlphaESS mobile-app endpoints, and it does not bypass AlphaESS write limits.
  The two switch devices are advertised as placeholders and return `functionNotSupported`.
  Enable controls only after AlphaESS supplies a documented, supported control API.
- **Persistence:** setup values are encrypted in `config.enc`. On Render, use a persistent
  disk mounted at the app's working directory or provide a durable `CONFIG_PATH`; otherwise
  the file may be lost on redeploy.

## Run locally

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export AUTH_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export TIMEZONE=Europe/Amsterdam
uvicorn main:app --host 0.0.0.0 --port 8000
```

Open `/setup` and authenticate with HTTP Basic:
- username: `setup`
- password: the value of `AUTH_SECRET`

The setup form saves the OpenAPI App ID, App Secret, inverter/system serial number,
and timezone. Environment variables override the encrypted file.

Open `/dashboard?key=YOUR_AUTH_SECRET` for live telemetry.

## Environment variables

| Variable | Required | Description |
|---|---:|---|
| `AUTH_SECRET` | Yes | Random secret, at least 24 characters; protects setup/dashboard and signs the local config key |
| `ALPHAESS_APP_ID` | No | AlphaESS OpenAPI App ID; overrides encrypted config |
| `ALPHAESS_APP_SECRET` | No | AlphaESS OpenAPI App Secret; overrides encrypted config |
| `ALPHAESS_SYS_SN` | No | AlphaESS system/inverter serial number; overrides encrypted config |
| `TIMEZONE` | No | Defaults to `Europe/Amsterdam` |
| `CONFIG_PATH` | No | Defaults to `config.enc` |

Do not commit `.env`, `config.enc`, or credentials. Back up `AUTH_SECRET` securely:
without it, the encrypted config cannot be decrypted.

## Deployment

- **Render:** create a Web Service from this repository using the included `render.yaml`.
  Set `AUTH_SECRET` to a strong secret in the Render dashboard. Attach persistent storage
  if you want the encrypted config file to survive redeployments.
- **Railway:** deploy from the included Dockerfile and set the environment variables.
- **Cloud Run:** deploy the Dockerfile and provide secrets through Secret Manager. For
  persistent config, use a managed persistent store rather than the container filesystem.

Container command:

```bash
uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}
```

## Google Home Console

Create a Cloud-to-Cloud integration in the Google Home Developer Console:
https://console.home.google.com/

Use these endpoint URLs after deployment:

- Authorization URL: `https://YOUR-DOMAIN/auth`
- Token URL: `https://YOUR-DOMAIN/token`
- Fulfillment URL: `https://YOUR-DOMAIN/smarthome`

Configure the OAuth client and test account-linking against your deployed HTTPS domain.
Google's Cloud-to-Cloud documentation:
https://developers.home.google.com/cloud-to-cloud

## Important production hardening before public use

1. Configure HTTPS and a strong `AUTH_SECRET`.
2. Use a persistent encrypted volume or external secret store.
3. Replace the in-memory one-time OAuth code store with Redis or a database before
   running multiple instances or relying on codes across restarts.
4. Validate AlphaESS SDK response field names against your account's actual API payload.
5. Add vendor-supported command endpoints only after confirming the official API contract.
6. Review Google's current EnergyStorage trait schema and test SYNC/QUERY in the
   Developer Console before production certification.

**This repository is a starter implementation, not a production-certified integration.**
The current OAuth token implementation is intentionally minimal and must be replaced
with per-user, expiring, securely stored tokens and registered redirect-URI validation
before exposing the service publicly.

## Health

`GET /health` returns `{"status":"ok"}`.
