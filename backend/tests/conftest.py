import json
import os
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["SEEKWISE_NO_KEYRING"] = "1"
os.environ["SEEKWISE_NO_SCHEDULER"] = "1"

RESUME = """Priya Raman
QA engineer with 4 years of experience in functional and API testing for fintech and e-commerce products.
Tested UPI payment flows end to end and logged 300+ defects in Jira.
Built a Selenium and Java regression suite of 220 tests for the checkout module.
Automated REST API checks in Postman and Newman for 40 endpoints.
Skills: Selenium, Java, TestNG, Postman, SQL, Jira, Agile
B.E. Computer Science, Anna University, 2020
"""

GREENHOUSE = {
    "jobs": [
        {"id": 1, "title": "QA Automation Engineer", "location": {"name": "Bengaluru, India"}, "absolute_url": "https://example.com/1",
         "updated_at": "2026-12-01T10:00:00Z",
         "content": "&lt;p&gt;3-6 years. Selenium, Java, TestNG, Jenkins and API testing with Postman. Hybrid. CTC 15-20 LPA. Notice period up to 60 days.&lt;/p&gt;"},
        {"id": 2, "title": "Senior Backend Developer", "location": {"name": "Pune, India"}, "absolute_url": "https://example.com/2",
         "updated_at": "2026-12-01T10:00:00Z", "content": "Go, Kubernetes, 8+ years"},
        {"id": 3, "title": "QA Engineer, Payments", "location": {"name": "Chennai"}, "absolute_url": "https://example.com/3",
         "updated_at": "2026-12-02T10:00:00Z", "content": "Functional testing of UPI payments, API testing, SQL, Jira. 4-7 years."},
    ]
}
LEVER = [
    {"id": "a", "text": "QA Automation Engineer", "categories": {"location": "Bangalore"}, "hostedUrl": "https://example.com/dup",
     "applyUrl": "https://example.com/dup/apply", "descriptionPlain": "Selenium Java. 3-6 years.", "createdAt": 1764500000000, "workplaceType": "hybrid"},
]


def fake_sources(request: httpx.Request) -> httpx.Response:
    u = str(request.url)
    if "greenhouse" in u:
        return httpx.Response(200, json={**GREENHOUSE, "company_name": "Kaveri Mobility"})
    if "lever" in u:
        # same company + title + city as greenhouse job 1 -> must be de-duplicated
        return httpx.Response(200, json=[{**LEVER[0]}])
    return httpx.Response(404)


class FakeOpenAI:
    """OpenAI-compatible endpoint that returns canned JSON per feature and reports token usage."""

    def __init__(self, answers):
        self.answers = answers
        self.calls = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        system = body["messages"][0]["content"]
        self.calls.append(system)
        for key, ans in self.answers.items():
            if key in system:
                content = ans if isinstance(ans, str) else json.dumps(ans)
                return httpx.Response(200, json={"choices": [{"message": {"content": content}}], "usage": {"prompt_tokens": 1000, "completion_tokens": 200}})
        return httpx.Response(200, json={"choices": [{"message": {"content": "{\"ok\": true}"}}], "usage": {"prompt_tokens": 5, "completion_tokens": 3}})


@pytest.fixture
def tmp_data(tmp_path, monkeypatch):
    import seekwise.config as cfg
    monkeypatch.setattr(cfg, "_FALLBACK", tmp_path / "secrets.json")
    return tmp_path


@pytest.fixture
def client(tmp_data):
    from fastapi.testclient import TestClient
    from seekwise.main import create_app
    app = create_app(tmp_data / "t.db", scheduler=False, http_transport=httpx.MockTransport(fake_sources))
    return TestClient(app)
