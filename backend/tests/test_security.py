import pytest

from seekwise.mcp_tools import Tools
from seekwise.db import Database
from seekwise.pipeline import web_link
from seekwise.sources import UnsafeURL, check_public_url


@pytest.mark.parametrize("url", ["http://192.168.1.1/admin", "http://localhost:8000/api/export", "http://169.254.169.254/latest",
                                 "file:///etc/passwd", "http://[::1]/", "http://10.0.0.5/"])
def test_job_links_cannot_reach_the_users_network(url):
    with pytest.raises(UnsafeURL):
        check_public_url(url)


def test_only_web_links_become_buttons():
    assert web_link("javascript:alert(1)") is None and web_link("file:///C:/x") is None
    assert web_link(" https://jobs.example/1 ") == "https://jobs.example/1"


def test_mcp_will_not_read_hidden_or_app_folders(tmp_path):
    t = Tools(Database(tmp_path / "s.db"))
    secret = tmp_path / ".ssh" / "notes.txt"
    secret.parent.mkdir()
    secret.write_text("private")
    with pytest.raises(ValueError, match="ordinary folder"):
        t.read_resume_file(str(secret))
    if any(p.startswith(".") or p.lower() == "appdata" for p in tmp_path.parts[1:]):
        pytest.skip("temp folder itself is under AppData on this machine")
    ok = tmp_path / "cv.txt"
    ok.write_text("Test engineer with 4 years of Selenium and Python.")
    assert "Selenium" in t.read_resume_file(str(ok))["text"]
