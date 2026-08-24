import unittest

from app.config import Settings
from app.services.firecrawl_gateway import FirecrawlGateway
from app.services.retrieval_pipeline import RetrievalPipeline


class FakeFirecrawlClient:
    def search(self, query: str, **kwargs):
        assert "country" not in kwargs
        assert kwargs["location"] == "India"
        return {
            "data": {
                "web": [
                    {
                        "title": "A random article about Python",
                        "url": "https://example.com/python-history",
                        "description": "Python programming language background",
                    },
                    {
                        "title": "History and License",
                        "url": "https://docs.python.org/3/license.html",
                        "description": "Python was created by Guido van Rossum.",
                    },
                    {
                        "title": "Discussion",
                        "url": "https://reddit.com/r/python/example",
                        "description": "Who created Python?",
                    },
                ]
            }
        }

    def scrape(self, url: str, **kwargs):
        if "docs.python.org" in url:
            return {
                "markdown": (
                    "# Python history\n\n"
                    "Python was created in the early 1990s by Guido van Rossum "
                    "at Stichting Mathematisch Centrum in the Netherlands."
                )
            }
        return {"markdown": "Python is a programming language with a long history."}


class RetrievalPipelineTests(unittest.TestCase):
    def setUp(self) -> None:
        settings = Settings(
            firecrawl_api_key="fc-test",
            search_result_limit=10,
            scrape_top_k=2,
            evidence_chunks_per_page=1,
            chunk_size=300,
            chunk_overlap=20,
        )
        gateway = FirecrawlGateway(api_key="fc-test", client=FakeFirecrawlClient())
        self.pipeline = RetrievalPipeline(gateway=gateway, settings=settings)

    def test_primary_source_is_promoted_and_evidence_is_returned(self) -> None:
        response = self.pipeline.retrieve("Python was created by Guido van Rossum.")

        self.assertEqual(response.searched_results, 3)
        self.assertEqual(response.scraped_pages, 2)
        self.assertEqual(str(response.candidates[0].url), "https://docs.python.org/3/license.html")
        self.assertTrue(response.candidates[0].primary_source)
        self.assertTrue(response.candidates[0].selected_for_scrape)
        self.assertIn("Guido van Rossum", response.evidence[0].text)

    def test_discovery_only_source_is_not_selected(self) -> None:
        response = self.pipeline.retrieve("Python was created by Guido van Rossum.")
        reddit = next(item for item in response.candidates if "reddit.com" in str(item.url))

        self.assertEqual(reddit.source_tier, 5)
        self.assertFalse(reddit.selected_for_scrape)


if __name__ == "__main__":
    unittest.main()
