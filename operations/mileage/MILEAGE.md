# Mileage Tracking

Load this file when tracking business mileage, scanning calendar for trips, or reviewing driving records.

## File Inventory

| File | Format | Purpose |
|------|--------|---------|
| `trips.jsonl` | JSONL | Append-only mileage log — one entry per departure-to-return cycle |
| `locations.yaml` | YAML | Address book + cached driving distances between location pairs |

## Data Model

Each entry in `trips.jsonl` is a **trip** — one leg from an origin to a destination. The schema header in `trips.jsonl` is authoritative; read it before writing. As shipped:

**Required fields:** `date`, `origin`, `destination`, `miles`
**Optional fields:** `client`, `purpose`, `round_trip`

- `round_trip: true` means the logged `miles` already covers there-and-back (otherwise `miles` is one-way).
- `client` cross-references `clients/registry.jsonl` — don't duplicate client data here.
- Personal trips are skipped entirely — they never enter `trips.jsonl`.

> If you want a richer model (multi-leg chained days, per-trip status/deductible flags, `source_events` dedup), extend the schema header first — bump `_version` and add the fields to `_required`/`_optional` — so `append_jsonl.py` validates the new shape. The doc and the header must agree.

## Workflow

Use the `/mileage-tracker` skill to run the full workflow. Summary:

1. Query `{email}@{org}.com` calendar in **weekly batches** via `mcp__hardened-workspace__get_events`
2. Classify locations (physical-first; virtual-only excluded)
3. Match events to clients via `clients/registry.jsonl` calendar_keywords
4. Flag unmatched events with physical locations for {user} to categorize
5. Skip events already logged (deduplicate on date + origin/destination)
6. Single-event days: auto-confirm route. Multi-event days: interactive review.
7. Calculate distances from `locations.yaml` cache. Use `/distance-lookup` on cache miss (batch mode for >2).
8. Append confirmed trips to `trips.jsonl`

## Distance Calculation

Distances are cached in `locations.yaml` under the `distances` key. On cache miss, the `/distance-lookup` skill calculates driving distance via the OpenRouteService API. {user} validates the resolved addresses before the distance is accepted and cached. API key is available as the `$ORS_API_KEY` environment variable (set in `.claude/settings.local.json`, gitignored).

## Rules

- **trips.jsonl is append-only.** Never delete entries. To correct a trip, append a new row noting the correction in `purpose`.
- **All dates use ISO 8601 format.**
- **Cached distances are one-way.** A round trip (home → X → home) is `2×` the cached distance; record it with `round_trip: true`.
- **Cross-reference `clients/registry.jsonl`** for client matching — don't duplicate client data here.
