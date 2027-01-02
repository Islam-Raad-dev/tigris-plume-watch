# Real Local API Test Fixtures (`TEST DATA ONLY`)

`realApiResponses.json` contains **TEST DATA ONLY**, copied verbatim from live HTTP responses of the local read-only FastAPI backend (`uvicorn tpw.api.app:app`) running against local `data/tpw.db` on `2027-01-02` (with an isolated temporary preview cache directory and zero writes to `data/`).

- Do **not** treat these files as live monitoring readings or production data.
- Do **not** edit Arabic advisory strings, metrics, or coordinates inside these fixtures by hand.
- If the backend OpenAPI contract ever changes in a future approved ADR, regenerate `src/api/openapi.generated.ts` (`npm run gen:api-types`) and recapture these fixtures from the live local API.
