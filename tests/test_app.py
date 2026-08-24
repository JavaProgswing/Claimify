import unittest

from fastapi.testclient import TestClient

from app.main import app


class AppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    def test_frontend_is_served(self) -> None:
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Evidence before", response.text)

    def test_static_assets_are_served(self) -> None:
        self.assertEqual(self.client.get("/static/styles.css").status_code, 200)
        self.assertEqual(self.client.get("/static/app.js").status_code, 200)
        self.assertEqual(self.client.get("/static/favicon.svg").status_code, 200)

    def test_api_routes_are_documented(self) -> None:
        paths = self.client.get("/openapi.json").json()["paths"]

        self.assertIn("/retrieve", paths)
        self.assertIn("/verify", paths)
        self.assertIn("/health", paths)


if __name__ == "__main__":
    unittest.main()
