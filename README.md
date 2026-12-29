# Liebherr Data Capture

Reads Liebherr fridges, freezers and wine cabinets from the
[SmartDevice Home API](https://www.home-assistant.io/integrations/liebherr/) and
stores the values in InfluxDB 2. Read-only: only GET requests are sent.

The API is a cloud service in beta, so it needs internet access and may change.

## API key

1. Connect the appliance to Wi-Fi with the Liebherr SmartDevice app.
2. In the app's settings, open "Become a beta tester" (or "Beta features") and
   activate the HomeAPI.
3. Generate a key and copy it. It can be copied only once; generating a new one
   revokes the old one.

The key can also control your appliances, so keep it private.

## Start here: probe

Shows what the API reports for your appliances. Needs Python 3.11 or newer.

```bash
cp .env.example .env   # then add LIEBHERR_API_KEY
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m liebherr_capture probe
```

Serial numbers are left out, but look the output over before sharing it.

## Run

```bash
docker compose up -d --build
```

Without Docker: `.venv/bin/python -m liebherr_capture`. Set `LIEBHERR_DRY_RUN=true`
to log points without writing them.

## Data

| Measurement | Tags | Fields |
|---|---|---|
| `liebherr_appliances` | `device`, `type`, `model_name`, `compartment` (`fridge`, `freezer`, `wine`), `zone`, `position` | `current`, `desired`, `min`, `max`, `unit`, `superfrost`, `supercool`, `icemaker_mode`, `hydrobreeze_mode`, `biofreshplus_mode`, `door_state`, `open` |
| `liebherr_appliances` | `device`, `type`, `model_name` (whole appliance) | `partymode`, `nightmode`, `light_level`, `light_max` |
| `liebherr_status` | `device`, `type`, `model_name` | `reachable` |

- `device` is the nickname from the app, else the model name. Renaming an
  appliance starts a new series.
- `model_name` is that name followed by the model, as in
  [miele-data-capture](https://github.com/ejci/miele-data-capture).
- `type` is `fridge`, `freezer`, `combi` or `wine`.
- `zone` is numbered from the top, starting at 0.
- `compartment` is worked out here: a zone that cannot be set above freezing is a
  freezer. A wine cabinet has two `wine` zones, told apart by `position`.
- `current`, `desired`, `min`, `max`, `unit` and `open` mean the same as in
  [samsung-data-capture](https://github.com/ejci/samsung-data-capture).
- `reachable=false` means the appliance could not be read on that poll, which can
  also be the API not answering.
- A field is left out when the appliance does not report it. `door_state` and
  `open` exist only on appliances with an automatic door.
- The API offers no power or energy data.
- `application_errors` records a failure once, when it starts or changes.
  `service=liebherr-data-capture` tells this app apart.
- Serial numbers are not stored.

## Rate limits

Liebherr limits the number of calls but does not publish the limit. Each poll is
one call per appliance, plus the appliance list every 15 minutes. The API
sometimes does not answer at all, so a request that times out after 10 seconds is
tried up to three times. If an appliance still cannot be read, it is read again
after 60 seconds, up to three times, before waiting for the next poll. A rejected
key or a "too many requests" answer is not repeated this way. After a "too many
requests" answer the collector waits five poll intervals, but no longer than an
hour, or one interval if that is longer.

## Tests

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

Not affiliated with or endorsed by Liebherr. MIT licensed, see [LICENSE](LICENSE).
