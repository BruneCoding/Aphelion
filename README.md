# Aphelion

Live Starship telemetry dashboard — altitude, speed, orbit and ground track from
countdown to landing, on charts, a map and a 3D globe. Past flights can be replayed.

## Run

```bash
python3 server.py
```

Then open http://localhost:8080. The server serves the site from disk, gzip-compresses
text assets, and proxies anything not stored locally (live API feeds, weather tiles,
subdomain assets) to the upstream hosts, caching static files as they are fetched so
offline mode improves over time.

Any static file host works too (GitHub Pages, Netlify, nginx, `python3 -m http.server`),
but live telemetry, weather tiles and the archive stylesheet are then fetched directly
from the upstream APIs by the browser, as on the original site.

## What's inside

- `index.html` — live dashboard (2D charts, map, 3D globe, streamer mode, replays)
- `flights.html` — compare every recorded flight on one set of charts
- `archive.html` — flight data archive (CSV / JSON downloads)
- `streaming-mode.html` — OBS capture setup guide
- `privacy.html` — privacy policy
- `assets/` — app bundles, design system (`aphelion.css`), Geist fonts, imagery
- `lib/` — self-hosted Cesium 1.124 and Leaflet 1.9.4
- `api/`, `clouds.stardash.live/` — cached upstream API payloads and weather data

External links and APIs are unchanged and point at the original upstream services.
Live data endpoints (`/api/feed`, `/api/holds`, `/api/history`, `/api/streams`,
`/api/wx`) resolve to `https://stardash.live/api/...` and the weather manifests to
`https://clouds.stardash.live/` directly from the browser; all upstream endpoints
send `access-control-allow-origin: *`, so the dashboard works from any host.
`/api/lib/cesium-1.124.0.js` is served locally from `api/lib/`. Globe imagery tiles
(`/tiles/v2/...`) load from `https://stardash.live/tiles/v2/` the same way.
