"""The desktop window can be constructed and can read a pasted page."""

import pytest

QUIZ_HTML = """
<html><body>
<h1>Check your understanding</h1>
<form data-assessment="quiz">
<fieldset>
<legend>What is a token?</legend>
<label><input type="radio" name="q1" value="A"> A unit of text</label>
<label><input type="radio" name="q1" value="B"> A GPU fan</label>
</fieldset>
</form>
<p>Answer the assessment yourself. The assistant will not submit it.</p>
</body></html>
"""


def test_window_opens_and_interprets_pasted_page(tmp_path, monkeypatch):
    pytest.importorskip("customtkinter")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    try:
        from deepmind_autopilot.ui.app import AutopilotApp

        app = AutopilotApp(root=tmp_path)
    except Exception as exc:
        message = str(exc).lower()
        if "display" in message or "tcl" in message:
            pytest.skip("No desktop display is available")
        raise
    try:
        app.update()
        for name in ("dashboard", "browser", "reading", "mcq", "lab", "progress", "logs", "settings"):
            app.show(name)
            app.update()
        app.pages["dashboard"]._run(app.controller.start)
        assert app.controller.status().run_state == "running"
        browser = app.pages["browser"]
        browser.preview.insert("1.0", QUIZ_HTML)
        browser.url_entry.delete(0, "end")
        browser.url_entry.insert(0, "https://www.skills.google/focuses/11")
        browser._paste()
        app.update()
        assert app.snapshot is not None
        assert app.snapshot.kind == "mcq"
        assert app.snapshot.questions[0].options[0].text.startswith("A unit")
        settings = app.pages["settings"]
        app.show("settings")
        settings.model.delete(0, "end")
        settings.model.insert(0, "gemini-2.5-flash")
        settings._save()
        assert app.controller.settings.gemini_model == "gemini-2.5-flash"
        assert app.controller.status().last_error == ""
    finally:
        app._on_close()
