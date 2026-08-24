# Claimify

Claimify is the retrieval foundation for an auditable claim-verification system. It searches the live web with Firecrawl, ranks sources using Claimify's own authority policy, scrapes only the strongest candidates, and returns the most relevant evidence passages.

This first milestone exposes `POST /retrieve`, not `POST /verify`. It finds evidence but does not yet label a claim as supported or contradicted.

## Pipeline

```text
Claim
  -> Firecrawl Search (metadata only)
  -> local source-authority + relevance ranking
  -> Firecrawl Scrape (top URLs only)
  -> markdown chunking
  -> local evidence-passage ranking
  -> auditable candidates + evidence response
```

Firecrawl discovers and extracts sources. Claimify decides how authoritative and relevant those sources are.

## Setup on Windows

1. Create a Firecrawl account at [firecrawl.dev](https://firecrawl.dev/) and copy the API key from the dashboard.
2. Run `py -m venv .venv`, activate with `.\.venv\Scripts\Activate.ps1`, then run `pip install -r requirements.txt`.
3. Run `Copy-Item .env.example .env` and set `FIRECRAWL_API_KEY=fc-your-real-key`.
4. Start with `uvicorn app.main:app --reload`.

Open <http://127.0.0.1:8000/docs> and try:

```json
{"claim": "Power banks are allowed only in cabin baggage on flights in India."}
```

The key stays server-side and `.env` is ignored by Git.

## Configuration

| Variable | Default | Purpose |
| --- | ---: | --- |
| `FIRECRAWL_API_KEY` | required | Firecrawl server API key |
| `SEARCH_RESULT_LIMIT` | `10` | Metadata-only search candidates |
| `SCRAPE_TOP_K` | `3` | Highest-ranked pages to scrape |
| `EVIDENCE_CHUNKS_PER_PAGE` | `1` | Best evidence passage per source |
| `SEARCH_LOCATION` | `India` | Search geo-targeting |
| `CHUNK_SIZE` | `1200` | Approximate characters per chunk |
| `CHUNK_OVERLAP` | `180` | Shared context between chunks |

## Current limitations

- Relevance is a lightweight local lexical score, so no model download or extra API key is needed.
- Source tiers are an initial registry plus government/academic heuristics.
- Boilerplate headings are penalized and one passage per source is returned by default.
- Source-independence clustering and NLI verdicts are intentionally deferred.

## Tests

Tests use a fake Firecrawl client and consume no credits: `python -m unittest discover -s tests -v`.
