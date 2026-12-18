from dataclasses import replace

from deepmind_autopilot.agents.mcq import MCQAgent
from deepmind_autopilot.agents.reading import ReadingAgent
from deepmind_autopilot.ai.gemini import GeminiClient
from deepmind_autopilot.browser.parse import PageSnapshot, parse_page
from deepmind_autopilot.database.store import Database
from deepmind_autopilot.utils.config import settings_from_env
from deepmind_autopilot.utils.control import RunControl
from deepmind_autopilot.utils.logging_setup import LogBus


def _setup(tmp_path):
    settings = replace(settings_from_env(tmp_path), gemini_api_key="test")
    db = Database(settings.database_path)
    db.ensure_curriculum()
    log = LogBus(settings.log_path)
    return settings, db, log


def test_reading_agent(tmp_path) -> None:
    settings, db, log = _setup(tmp_path)
    transport = lambda _system, _user, _tokens: (
        '{"summary":"A summary","definitions":[],"revision_notes":["Note"],"checkpoints":[]}'
    )
    agent = ReadingAgent(GeminiClient(settings, transport=transport), db, RunControl(), log)
    snapshot = PageSnapshot(
        url="https://www.skills.google/focuses/1",
        title="Reading",
        kind="reading",
        visible_text="A useful reading passage " * 8,
    )
    result = agent.summarize(snapshot)
    assert result.summary == "A summary"
    assert result.revision_notes == ("Note",)
    db.close()


def test_mcq_agent_reviews_without_submitting(tmp_path) -> None:
    settings, db, log = _setup(tmp_path)
    transport = lambda _system, _user, _tokens: (
        '{"questions":[{"id":"q1","suggested_answer":"B","confidence":0.8,'
        '"explanation":"B is best","option_analysis":[]}]}'
    )
    agent = MCQAgent(GeminiClient(settings, transport=transport), db, RunControl(), log)
    snapshot = parse_page(
        "https://www.skills.google/focuses/1",
        '<fieldset><legend>Pick one</legend>'
        '<label><input type="radio" name="q1" value="A">A</label>'
        '<label><input type="radio" name="q1" value="B">B</label></fieldset>',
    )
    result = agent.review(snapshot)
    assert result.reviews[0].suggested_answer == "B"
    assert result.state == "awaiting_review"
    db.close()
