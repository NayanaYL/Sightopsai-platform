import asyncio
import json
import os
import unittest
from unittest.mock import patch

os.environ.setdefault("JWT_SECRET", "model-library-test-secret")

from app.core.security import create_access_token
from app.database import client
from app.main import app


class FakeModelCursor(list):
    def sort(self, key, direction):
        return self


class FakeModelCollection:
    def find(self, query, projection=None):
        return FakeModelCursor()


class ModelLibraryApiTests(unittest.TestCase):
    @classmethod
    def tearDownClass(cls):
        client.close()

    def request(self, path, token=None):
        headers = []
        if token:
            headers.append((b"authorization", ("Bearer " + token).encode()))
        scope = {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": path.split("?", 1)[0],
            "raw_path": path.split("?", 1)[0].encode(),
            "query_string": path.split("?", 1)[1].encode() if "?" in path else b"",
            "root_path": "",
            "headers": headers,
            "server": ("testserver", 80),
            "client": ("testclient", 1234)
        }
        messages = []
        request_sent = False

        async def receive():
            nonlocal request_sent
            if request_sent:
                return {"type": "http.disconnect"}
            request_sent = True
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            messages.append(message)

        asyncio.run(app(scope, receive, send))
        response = next(item for item in messages if item["type"] == "http.response.start")
        body = b"".join(
            item.get("body", b"")
            for item in messages
            if item["type"] == "http.response.body"
        )
        return response["status"], json.loads(body)

    def test_model_library_requires_jwt_authentication(self):
        status, response = self.request("/api/model-library/datasets")

        self.assertEqual(status, 401)
        self.assertIn("Invalid or expired", response["detail"])

    def test_registry_returns_only_the_selected_pcb_side_methods(self):
        token = create_access_token("operator-1")

        with (
            patch("app.core.security.get_user_by_id", return_value={
                "id": "operator-1",
                "is_active": True
            }),
            patch("app.services.model_library_service.ai_models_collection", FakeModelCollection())
        ):
            top_status, top = self.request(
                "/api/model-library/registry?domain=pcb-pcba&category=top_side",
                token
            )
            bottom_status, bottom = self.request(
                "/api/model-library/registry?domain=pcb-pcba&category=bottom_side",
                token
            )

        top_method_ids = {
            method["id"]
            for engine in top["engines"]
            for method in engine["compatible_methods"]
        }
        bottom_method_ids = {
            method["id"]
            for engine in bottom["engines"]
            for method in engine["compatible_methods"]
        }
        self.assertEqual(top_status, 200)
        self.assertEqual(bottom_status, 200)
        self.assertEqual(len(top_method_ids), 5)
        self.assertEqual(len(bottom_method_ids), 5)
        self.assertTrue(all(method_id.startswith("pcb.top.") for method_id in top_method_ids))
        self.assertTrue(all(method_id.startswith("pcb.bottom.") for method_id in bottom_method_ids))


if __name__ == "__main__":
    unittest.main()
