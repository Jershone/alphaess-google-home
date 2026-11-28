# AlphaESS Google Home Bridge

FastAPI bridge for AlphaESS OpenAPI monitoring, documented charge/discharge schedule controls,
a mobile-friendly dashboard, and Google Home Cloud-to-Cloud SYNC/QUERY/EXECUTE routes.

## Features

- Live telemetry: `soc`, `pbat`, `ppv`, `pgrid`, and `pload`.
- Dashboard controls using only the documented `alphaessopenapi` SDK methods:
  - Charge battery: enables grid charging with a one-hour time window, rounded down to
    the current local 15-minute boundary, and a 100% charge ceiling.
  - Stop charging: disables grid charging and clears both legacy charge periods.
  - Hold discharge: sets `ctrDis=0`, preserving the existing discharge cutoff and time periods.
  - Resume discharge: sets `ctrDis=1`, preserving the existing discharge cutoff and time periods.
- Google Home On/Off devices for grid charging and battery discharge.
- Encrypted local configuration storage.

## Important AlphaESS control behaviour

The charge API configures a **grid-charge permission window**. It does not guarantee that the
inverter will immediately draw power from the grid; inverter firmware, system mode, account
permissions, and other AlphaESS controls still apply.

The legacy `updateChargeConfigInfo` and `updateDisChargeConfigInfo` endpoints replace the
complete corresponding schedule. The bridge sends all required fields. For discharge toggles,
it reads the current schedule first and preserves the other fields.

AlphaESS documentation describes these legacy schedule writes as limited to once per 24 hours.
If AlphaESS rejects a write, the dashboard displays the returned API code, message, and
extended message when present. A write that is rejected by AlphaESS is not retried automatically.
Some installations may have different permissions or newer scheduling APIs; verify behaviour
with your AlphaESS account before relying on automation.

The one-hour charge window is refused if its calculated end crosses local midnight, because the
legacy two-period time-of-day API cannot safely represent that case in this implementation.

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

Open `/dashboard?key=YOUR_AUTH_SECRET` for telemetry and controls.

## Environment variables

| Variable | Required | Description |
|---|---:|---|
| `AUTH_SECRET` | Yes | Random secret, at least 24 characters; protects setup/dashboard and derives the local config encryption key |
| `GOOGLE_OAUTH_CLIENT_ID` | Yes for Google Home | OAuth client ID entered in Google Home Developer Console |
| `GOOGLE_OAUTH_CLIENT_SECRET` | Yes for Google Home | Matching OAuth client secret; keep it only in Render environment variables and Google Console |
| `GOOGLE_LINK_PASSWORD` | Yes for Google Home | Private password entered on the AlphaESS approval page when linking Google |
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

## Production hardening still required

This repository remains a starter implementation, not a production-certified integration.
Before exposing it publicly:

1. Configure HTTPS and a strong `AUTH_SECRET`.
2. Use persistent encrypted storage or an external secret store.
3. Replace the in-memory OAuth code store with durable storage before using multiple instances.
4. Replace the minimal OAuth token flow with per-user, expiring tokens and registered
   redirect-URI validation.
5. Review Google's current EnergyStorage trait schema and test SYNC/QUERY/EXECUTE in the
   Developer Console.
6. Verify charge/discharge control behaviour and rate limits on the specific AlphaESS system.

## Health

`GET /health` returns `{"status":"ok"}`.
