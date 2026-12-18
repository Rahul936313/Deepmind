"""Assistants with a fake Gemini transport and a fake browser."""

import json

from deepmind_autopilot.browser.parse import NavControl, ProgressEvidence, parse_page
from deepmind_autopilot.browser.session import PlaywrightSession
from deepmind_autopilot.controller import build_controller
from deepmind_autopilot.utils.config import settings_from_env
from deepmind_autopilot.utils.errors import ActionBlocked, UnsafeCodeError


class FakeSession:
    def __init__(self, settings) -> None:
        self.settings = settings

    def connect(self) -> str:
        return "Connected"

    def disconnect(self) -> None:
        return None

    def snapshot(self):
        return parse_page(
            "https://www.skills.google/paths/3135",
            "<html><title>AI Research Foundations</title></html>",
            "Course path " * 20,
        )

    def goto(self, url: str):
        return parse_page(url, "<html><title>Opened</title></html>", "Opened page " * 20)

    def activate(self, control, *, user_confirmed: bool):
        from deepmind_autopilot.browser.parse import ensure_click_allowed

        ensure_click_allowed(control.kind, user_confirmed=user_confirmed)
        return self.snapshot()

    def screenshot(self, dest):
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"\x89PNG" + b"0" * 40)
        return dest


def _controller(tmp_path, transport):
    return build_controller(tmp_path, session_factory=FakeSession, transport=transport)


def test_browser_policy_without_launching_chrome(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    session = PlaywrightSession(settings_from_env(tmp_path))
    try:
        session.goto("https://example.com/phish")
        raise AssertionError("external sites must be refused")
    except ActionBlocked:
        pass
    try:
        session.activate(NavControl("assessment_submit", "Submit", "#submit"), user_confirmed=True)
        raise AssertionError("submit must be refused")
    except ActionBlocked:
        pass
    try:
        session.activate(NavControl("next", "Next", "#next"), user_confirmed=False)
        raise AssertionError("unconfirmed navigation must be refused")
    except ActionBlocked:
        pass


def test_fake_browser_and_secret_logging(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    controller = _controller(tmp_path, transport=lambda *_args: '{"summary":"ok"}')
    try:
        assert controller.connect_browser() == "Connected"
        page = controller.open_course_path()
        assert page.is_skills_page
        assert "3135" in controller.status().current_activity or page.title
        shot = controller.browser.screenshot(tmp_path / "shot.png")
        assert shot.stat().st_size > 32
        try:
            controller.activate(NavControl("next", "Next", "#next"), user_confirmed=False)
            raise AssertionError("confirmation is required")
        except ActionBlocked:
            pass
        key = "AIzaSyA123456789012345678901234"
        controller.save_preferences({"gemini_api_key": key, "gemini_model": "gemini-2.5-flash"})
        controller.fail(RuntimeError(f"api_key={key}"))
        assert "AIza" not in controller.last_error
        assert all("AIza" not in record.message for record in controller.log.recent())
        controller.disconnect_browser()
        assert controller.status().browser_connected is False
    finally:
        controller.shutdown()


def test_reading_and_mcq_do_not_self_complete(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    def transport(system, user, _tokens):
        if "suggested_answer" in system:
            return json.dumps(
                {
                    "questions": [
                        {
                            "id": "q1",
                            "suggested_answer": "A",
                            "confidence": 0.82,
                            "explanation": "A token is a piece of text.",
                            "option_analysis": [
                                {"option": "A", "reason": "Matches the definition.", "correct": True},
                                {"option": "B", "reason": "Hardware is unrelated.", "correct": False},
                            ],
                        }
                    ]
                }
            )
        assert "Attention" in user
        return json.dumps(
            {
                "summary": "Attention weighs earlier tokens.",
                "definitions": [{"term": "token", "definition": "a piece of text"}],
                "revision_notes": ["Review queries, keys, and values."],
                "checkpoints": ["Move to the next section yourself."],
            }
        )

    controller = _controller(tmp_path, transport)
    try:
        reading = controller.interpret(
            "<html><h1>How attention works</h1><p>"
            + ("Attention lets a model weigh tokens. " * 8)
            + "</p></html>",
            "https://www.skills.google/focuses/10",
        )
        summary = controller.reading.summarize(reading)
        assert "tokens" in summary.summary
        assert summary.state == "in_progress"
        still = controller.reading.verify(summary.activity_id, ProgressEvidence(False, "No completion marker found"))
        assert still.state == "in_progress"
        done = controller.reading.verify(
            summary.activity_id,
            ProgressEvidence(True, "Found progress marker: activity completed"),
        )
        assert done.state == "completed"

        quiz = controller.interpret(
            """
            <html><body><h1>Quiz</h1><form data-assessment="1"><fieldset>
            <legend>What is a token?</legend>
            <label><input type="radio" name="q1" value="A"> A unit of text</label>
            <label><input type="radio" name="q1" value="B"> A GPU fan</label>
            </fieldset></form></body></html>
            """,
            "https://www.skills.google/focuses/11",
        )
        review = controller.mcq.review(quiz)
        assert review.state == "awaiting_review"
        assert review.reviews[0].suggested_answer == "A"
        assert review.reviews[0].confidence == 0.82
        pending = controller.mcq.verify(review.activity_id, quiz.progress)
        assert pending.state == "awaiting_review"
    finally:
        controller.shutdown()


def test_lab_solves_locally_and_refuses_scored_labs(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    def transport(system, _user, _tokens):
        if "scored cloud lab" in system:
            return json.dumps(
                {
                    "tasks": [
                        {
                            "id": "1",
                            "explanation": "Study the training objective yourself.",
                            "code": "print('should-not-run')",
                            "validation": "Check the lab console yourself.",
                        }
                    ]
                }
            )
        if "fixed_code" in system:
            return json.dumps(
                {
                    "fixed_code": "print('hello-lab')",
                    "explanation": "The quote was missing.",
                    "confidence": 0.9,
                }
            )
        return json.dumps(
            {
                "tasks": [
                    {
                        "id": "1",
                        "explanation": "Print the greeting so the check can see it.",
                        "code": "print('hello-lab')",
                        "validation": "hello-lab",
                    }
                ]
            }
        )

    controller = _controller(tmp_path, transport)
    try:
        local = controller.interpret(
            "Task 1: Print a greeting\nWrite a Python snippet that prints hello-lab for this study notebook.\n",
            "https://github.com/google-deepmind/ai-foundations/blob/main/course_1/gdm_lab_1_1_create_your_own_probability_distribution.ipynb",
        )
        plan = controller.lab.plan(local)
        assert plan.restricted is False
        assert plan.tasks[0].code == "print('hello-lab')"
        result, validation = controller.lab.execute(plan.tasks[0].code, confirm=True, expected=["hello-lab"])
        assert result.returncode == 0
        assert validation.passed is True
        notebook = controller.lab.write_notebook(tmp_path / "study.ipynb", plan.tasks[0])
        assert notebook.exists()

        scored = controller.interpret(
            "Task 1: Train the model\nThis challenge lab asks you to start lab and use temporary credentials.\n",
            "https://www.skills.google/focuses/132630?parent=catalog",
        )
        guided = controller.lab.plan(scored)
        assert guided.restricted is True
        assert all(task.code == "" for task in guided.tasks)
        assert "will not run" in guided.notice

        unsafe = controller.lab.fix_code("print('hello-lab'", "SyntaxError")
        assert "hello-lab" in unsafe.code
        try:
            controller.gemini._transport = lambda *_args: json.dumps(
                {"fixed_code": "import socket\nprint('x')", "explanation": "no", "confidence": 0.2}
            )
            controller.lab.fix_code("print('x')", "boom")
            raise AssertionError("unsafe fixes must be rejected")
        except UnsafeCodeError:
            pass
    finally:
        controller.shutdown()
