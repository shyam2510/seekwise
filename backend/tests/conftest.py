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

SEARCH_RESULTS = [
    {"title": "QA Automation Engineer", "company": "Kaveri Mobility", "location": "Bengaluru, Karnataka, India",
     "url": "https://careers.kaveri.example/jobs/1", "posted": "2 days ago", "snippet": "3-6 years. Selenium, Java, Jenkins."},
    {"title": "Senior Backend Developer", "company": "Nilgiri Systems", "location": "Pune, India",
     "url": "https://jobs.nilgiri.example/2", "posted": "today", "snippet": "Go, Kubernetes, 8+ years"},
    {"title": "QA Engineer, Payments", "company": "Nilgiri Fintech", "location": "Chennai",
     "url": "https://nilgiri-fintech.example/careers/3", "posted": "yesterday", "snippet": "Functional testing of UPI payments."},
    {"title": "Test Engineer", "company": "Old Co", "location": "Chennai",
     "url": "https://old.example/4", "posted": "60 days ago", "snippet": "old posting"},
    {"title": "QA Engineer", "company": "Ghost Ltd", "location": "Bengaluru",
     "url": "https://ghost.example/404", "posted": "today", "snippet": "a link that does not exist"},
    {"title": "QA Analyst", "company": "Vaigai Tech", "location": "Hyderabad",
     "url": "https://www.linkedin.com/jobs/view/123", "posted": "3 days ago", "snippet": "Manual testing, SQL."},
]

PAGES = {
    "https://careers.kaveri.example/jobs/1": "<h1>QA Automation Engineer</h1><p>3-6 years. Selenium, Java, TestNG, Jenkins and API testing with Postman. Hybrid. CTC 15-20 LPA.</p>",
    "https://jobs.nilgiri.example/2": "<h1>Senior Backend Developer</h1><p>Go, Kubernetes, 8+ years</p>",
    "https://nilgiri-fintech.example/careers/3": "<h1>QA Engineer</h1><p>Functional testing of UPI payments, API testing, SQL, Jira. 4-7 years.</p>",
}
opened: list[str] = []


def fake_sources(request: httpx.Request) -> httpx.Response:
    """The public web, as Seekwise sees it when it opens a posting."""
    u = str(request.url)
    opened.append(u)
    assert "linkedin.com" not in u, "Seekwise must never open LinkedIn"
    if u in PAGES:
        return httpx.Response(200, text=f"<html><body>{PAGES[u]}</body></html>")
    return httpx.Response(404)


def fake_gemini(request: httpx.Request) -> httpx.Response:
    """Gemini: answers web searches with SEARCH_RESULTS and scores jobs."""
    body = json.loads(request.content)
    if "tools" in body:
        text = "Here you go:\n```json\n" + json.dumps(SEARCH_RESULTS) + "\n```"
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": text}]}, "groundingMetadata": {"groundingChunks": []}}],
                                         "usageMetadata": {"promptTokenCount": 300, "candidatesTokenCount": 900}})
    answer = {"score": 82, "reasons": ["Selenium and API testing match"], "gaps": []}
    return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(answer)}]}}],
                                     "usageMetadata": {"promptTokenCount": 500, "candidatesTokenCount": 60}})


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
    app = create_app(tmp_data / "t.db", scheduler=False, http_transport=httpx.MockTransport(fake_sources), ai_transport=httpx.MockTransport(fake_gemini))
    return TestClient(app, headers={"X-Seekwise": "1"})
