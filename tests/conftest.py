"""Test setup. Every test starts from zero data: an empty data folder and database, exactly like a fresh install.
OpenAI is never called; tests that need AI output use the fake_ai fixture."""
import os
import shutil
import tempfile
from pathlib import Path

import pytest

# Must happen before anything imports jobportal.core.config, which reads JOBPORTAL_HOME once.
_HOME = Path(tempfile.mkdtemp(prefix="jobportal-test-"))
os.environ["JOBPORTAL_HOME"] = str(_HOME)
os.environ.pop("JOBPORTAL_PORT", None)
os.environ.pop("JOBPORTAL_CLAUDE_CODE", None)  # Claude Code is never listed unless a test adds it (tests/test_claude_code.py)

FIXTURES = Path(__file__).parent / "fixtures"

from jobportal.core import osutil as _osutil  # noqa: E402 (osutil reads no settings, so importing it here is safe)

# The real login item functions, before the login_items fixture swaps them out, for the tests of the functions themselves.
REAL_LOGIN_ITEM = (_osutil.set_login_item, _osutil.has_login_item)


@pytest.fixture(autouse=True)
def zero_data():
    """Before every test: close the database, empty the data folder and reset the in-memory state (profile status,
    run state, AI flags, started sign-ins), so each test starts like a fresh install."""
    from jobportal.ai import client as ai, signin
    from jobportal.candidate import profile
    from jobportal.core import bus, config, db
    db.close()
    for p in config.DATA.glob("*"):
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
        else:
            p.unlink(missing_ok=True)
    profile.status.update(busy=False, phase="", error=None)
    profile._last_failure.clear()
    bus.state.update(running=False, active_agents={}, tokens=0, model=None, ai_requests=0)
    ai.web_search_ok, ai._limit_hit_at = None, 0.0
    ai._plan.clear()
    ai._models.update(at=0.0, ids=[])
    signin._pending.clear()
    yield
    db.close()


@pytest.fixture(autouse=True)
def login_items(monkeypatch) -> list:
    """No test touches this computer's real login items (the Windows Run key, a LaunchAgent, an autostart entry).
    osutil.set_login_item only records each command it's asked to set (None to remove), in the list this returns.
    Tests of the real functions use REAL_LOGIN_ITEM with a home folder and an item name of their own."""
    asked: list = []
    monkeypatch.setattr(_osutil, "set_login_item", lambda command: asked.append(command) or True)
    monkeypatch.setattr(_osutil, "has_login_item", lambda: bool(asked and asked[-1]))
    return asked


def pytest_sessionfinish(session, exitstatus):
    """Delete the temporary data folder once every test has run."""
    shutil.rmtree(_HOME, ignore_errors=True)


@pytest.fixture
def sample_resume() -> str:
    """The fictional sample resume (tests/fixtures/sample_resume.md) as text."""
    return (FIXTURES / "sample_resume.md").read_text(encoding="utf-8")


class FakeAI:
    """Stands in for ai.run(): answers each purpose from `responses` (a dict, or a function of the prompt) and records
    every call in `calls`. A purpose with no response fails with AIError, like a real failed request."""

    def __init__(self):
        self.calls: list[dict] = []
        self.responses: dict = {}

    async def run(self, prompt, *, system, schema, stage, purpose, **kw):
        """ai.run()'s signature: record the call, then return the response for `purpose` with ai.run's own extras."""
        self.calls.append({"purpose": purpose, "stage": stage, "prompt": prompt, "system": system})
        out = self.responses.get(purpose)
        if callable(out):
            out = out(prompt)
        if out is None:
            from jobportal.ai.client import AIError
            raise AIError(f"no fake response for {purpose}")
        return {**out, "_tokens": 0, "_tools": {}}


@pytest.fixture
def fake_ai(monkeypatch) -> FakeAI:
    """Replace ai.run with a FakeAI for one test and hand it over, so the test can set responses and read calls."""
    from jobportal.ai import client as ai
    fake = FakeAI()
    monkeypatch.setattr(ai, "run", fake.run)
    return fake


STANDARD_ANSWERS = {
    "name": "Jordan Rivera", "email": "jordan.rivera@example.com", "phone": "(555) 010-0199", "city": "Columbus", "state": "Ohio",
    "country": "United States", "linkedin": "https://www.linkedin.com/in/jordan-rivera-example", "github": "", "website": "",
    "work_authorized": "yes", "sponsorship": "no", "citizenship": "us_citizen", "clearance": "none", "over_18": "yes",
    "education_level": "bachelor", "school": "Example State University", "field_of_study": "Computer Science",
    "graduation": "May 2027", "gpa": "3.4", "enrolled": "yes",
    "target_roles": ["Software Engineer", "IT Support Specialist"], "levels": ["internship", "entry"], "experience_years": "lt1",
    "job_types": ["internship", "full_time"], "work_modes": ["remote", "hybrid", "onsite"], "locations": ["Ohio", "Pittsburgh, PA"],
    "anywhere_us": "no", "relocate": "depends", "dream_companies": ["Example Robotics"], "gender": "decline",
    "writing_sample": "", "extra": "I also volunteer teaching Scratch to middle schoolers.",
}

PROFILE_OUT = {
    "facts": {"name": "Jordan Rivera", "email": "old@example.com", "phone": "", "city": "Columbus", "state": "OH",
              "links": {"site": "", "github": "https://github.com/jordan-rivera-example", "linkedin": ""},
              "school": "Example State University", "degree": "B.S. Computer Science", "graduation": "May 2027", "gpa": "",
              "work_authorization": "", "clearance": "", "skills": "Python, JavaScript, React, SQL"},
    "project_bank": "## Work Experience\n### Campus IT Help Desk - Student Technician\n- 40+ tickets a week\n\n## Projects\n### Budget Buddy - budgeting app\n- 120 users",
    "story_bank": "## Faster laptop imaging\nSituation: imaging took 45 minutes...",
    "targeting": "Target roles: Software Engineer, IT Support Specialist",
    "search_plan": {"role_families": ["Software engineering", "IT support"], "queries": ["software engineer intern", "it support intern"],
                    "dream_companies": ["Example Robotics"], "notes": "Lead with the help desk automation."},
    "provenance": [{"field": "school", "value": "Example State University", "source": "resume", "date": "2026-10-28"}],
    "skills_inventory": [{"skill": "Python", "category": "Languages", "level": "strong", "evidence": ["imaging script"]},
                         {"skill": "React", "category": "Frameworks", "level": "working", "evidence": ["Budget Buddy"]}],
    "changes": ["Built the profile from the resume and standard answers"],
    "open_questions": [{"question": "How many people used the imaging script?", "why": "A number strengthens the bullet.", "field": "project_bank"}],
}
