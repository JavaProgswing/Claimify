from dataclasses import dataclass
from typing import Any

from firecrawl import Firecrawl


class FirecrawlGatewayError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class SearchHit:
    title: str
    url: str
    description: str
    position: int


def _value(item: Any, *names: str, default: Any = None) -> Any:
    for name in names:
        if isinstance(item, dict) and name in item:
            return item[name]
        if hasattr(item, name):
            return getattr(item, name)
    return default


class FirecrawlGateway:
    def __init__(self, api_key: str, client: Any | None = None) -> None:
        self.client = client or Firecrawl(api_key=api_key, timeout=60, max_retries=2)

    def search(self, query: str, limit: int, location: str) -> list[SearchHit]:
        try:
            response = self.client.search(
                query,
                limit=limit,
                sources=["web"],
                location=location,
                ignore_invalid_urls=True,
            )
        except Exception as exc:
            raise FirecrawlGatewayError(f"Firecrawl search failed: {exc}") from exc

        web_results = _value(response, "web")
        if web_results is None:
            data = _value(response, "data", default=response)
            web_results = _value(data, "web", default=data if isinstance(data, list) else [])

        hits: list[SearchHit] = []
        seen_urls: set[str] = set()
        for position, result in enumerate(web_results or [], start=1):
            url = str(_value(result, "url", default="") or "").strip()
            if not url.startswith(("http://", "https://")) or url in seen_urls:
                continue
            seen_urls.add(url)
            hits.append(
                SearchHit(
                    title=str(_value(result, "title", default=url) or url).strip(),
                    url=url,
                    description=str(_value(result, "description", default="") or "").strip(),
                    position=position,
                )
            )
        return hits

    def scrape_markdown(self, url: str) -> str:
        try:
            document = self.client.scrape(
                url,
                formats=["markdown"],
                only_main_content=True,
            )
        except Exception as exc:
            raise FirecrawlGatewayError(f"Firecrawl could not scrape {url}: {exc}") from exc

        markdown = _value(document, "markdown", default="")
        if not markdown and isinstance(document, dict):
            markdown = _value(document.get("data", {}), "markdown", default="")
        return str(markdown or "").strip()
