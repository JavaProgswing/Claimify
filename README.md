# Claimify

Claimify verifies factual claims against live web evidence. It uses Firecrawl for search and extraction, ranks sources locally, compares focused evidence with a local NLI model, and returns an auditable verdict with the sources and scores behind it.

## What is included

- Responsive web application at `/`
- Live Firecrawl search and selective scraping
- Authority and relevance ranking
- Local DeBERTa NLI inference
- Independent-domain verdict aggregation
- Clean evidence excerpts with expandable model details
- FastAPI/OpenAPI endpoints for other clients
- A browser-extension client on the `extension` branch

## Pipeline

```text
Claim
  -> Firecrawl search
  -> source authority and relevance ranking
  -> scrape the strongest pages
  -> extract and rank evidence passages
  -> focus each passage around the claim
  -> local NLI comparison
  -> independent-domain aggregation
  -> supported / contradicted / disputed / insufficient
```

Firecrawl discovers and extracts sources. Claimify makes the ranking and verdict decisions.

## Run on Windows

1. Create a Firecrawl account at [firecrawl.dev](https://firecrawl.dev/) and copy its API key.
2. Create and activate the environment:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. Create the local configuration:

   ```powershell
   Copy-Item .env.example .env
   ```

4. Set `FIRECRAWL_API_KEY=fc-your-real-key` inside `.env`.
5. Start Claimify:

   ```powershell
   uvicorn app.main:app --reload
   ```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). The first verification can take longer while the local NLI model is downloaded and loaded. The Firecrawl key remains on the server and `.env` is ignored by Git.

## API

Interactive OpenAPI documentation is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

### Verify a claim

`POST /verify`

```json
{
  "claim": "Python was created by Guido van Rossum."
}
```

Expected response fields include:

- `verdict`: `SUPPORTED`, `CONTRADICTED`, `DISPUTED`, or `INSUFFICIENT`
- `confidence`: normalized verdict confidence from `0` to `1`
- `summary`: short human-readable result
- `scores`: weighted support, contradiction, and neutral totals
- `evidence`: source passages, NLI probabilities, and verdict-use flags
- `candidates`: all ranked search results
- `warnings`: recoverable scrape failures

### Retrieve evidence only

`POST /retrieve` accepts the same request body and returns ranked candidates and passages without running NLI.

### Health

`GET /health` reports Firecrawl configuration and whether the local NLI model has been loaded.

## Configuration

| Variable | Default | Purpose |
| --- | ---: | --- |
| `FIRECRAWL_API_KEY` | required | Firecrawl server API key |
| `SEARCH_RESULT_LIMIT` | `10` | Search candidates to rank |
| `SCRAPE_TOP_K` | `3` | Highest-ranked pages to scrape |
| `EVIDENCE_CHUNKS_PER_PAGE` | `1` | Best passages retained per page |
| `SEARCH_LOCATION` | `India` | Search geo-targeting |
| `CHUNK_SIZE` | `1200` | Approximate characters per chunk |
| `CHUNK_OVERLAP` | `180` | Shared context between chunks |
| `NLI_MODEL_NAME` | `cross-encoder/nli-deberta-v3-small` | Local NLI model |
| `NLI_DEVICE` | `auto` | `auto`, `cpu`, or `cuda` |
| `NLI_MAX_LENGTH` | `512` | Maximum NLI token length |
| `VERDICT_MIN_SCORE` | `0.12` | Minimum decisive weighted score |
| `VERDICT_DISPUTE_RATIO` | `0.70` | Conflict ratio for disputed verdicts |

## Browser extension

The extension implementation is isolated from the web application:

```powershell
git switch extension
```

Follow `README-extension.md` on that branch to load it as an unpacked Chromium extension. The extension connects to the same local Claimify API.

## Tests

Tests use fake Firecrawl and NLI clients, so they consume no credits:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
node --check app\static\app.js
```

## Interpretation

Claimify exposes evidence and model scores rather than presenting a verdict as absolute truth. Live sources can be incomplete or wrong, and NLI probabilities measure textual entailment rather than real-world certainty.
