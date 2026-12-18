"""Page classification, question extraction, and blocked actions."""

from deepmind_autopilot.browser.parse import (
    ensure_click_allowed,
    interpret_input,
    is_allowed_navigation,
    parse_page,
)
from deepmind_autopilot.utils.errors import ActionBlocked

READING_HTML = """
<html><head><title>Attention</title></head>
<body>
<h1>How attention works</h1>
<p>Attention lets a model weigh earlier tokens when it predicts the next one.
This reading is long enough to summarize and still belongs to the learner.</p>
<button data-nav="next">Next</button>
<button id="submit">Submit assessment</button>
</body></html>
"""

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
</body></html>
"""


def test_reading_page_keeps_submit_manual():
    page = parse_page("https://www.skills.google/focuses/10", READING_HTML, "")
    assert page.kind == "reading"
    assert page.is_skills_page
    kinds = {item.kind for item in page.navigation}
    assert "next" in kinds
    assert "assessment_submit" in kinds
    assert page.progress.verified is False


def test_quiz_options_are_extracted():
    page = interpret_input("https://www.skills.google/focuses/11", QUIZ_HTML)
    assert page.kind == "mcq"
    assert page.questions[0].prompt == "What is a token?"
    assert [option.key for option in page.questions[0].options] == ["A", "B"]


def test_completion_marker_is_real_text():
    page = interpret_input(
        "https://www.skills.google/focuses/11",
        "You have completed this activity. The progress status is saved.",
    )
    assert page.progress.verified is True


def test_login_and_loading_errors_are_visible():
    login = parse_page(
        "https://accounts.google.com/signin",
        "<html><title>Sign in</title></html>",
        "Sign in with your password to continue to Google Cloud Skills.",
    )
    assert login.kind == "login"
    broken = interpret_input("https://www.skills.google/paths/3135", "This site can’t be reached")
    assert broken.kind == "error"
    assert broken.load_error


def test_challenge_lab_is_restricted():
    page = interpret_input(
        "https://www.skills.google/focuses/132630?parent=catalog",
        "Challenge Lab: start lab, then use the temporary credentials in Cloud Console.",
    )
    assert page.restricted is True
    assert page.kind == "restricted_lab"


def test_navigation_allowlist_and_click_policy():
    assert is_allowed_navigation("https://www.skills.google/paths/3135")
    assert is_allowed_navigation("https://github.com/google-deepmind/ai-foundations")
    assert is_allowed_navigation("https://colab.research.google.com/github/google-deepmind/ai-foundations")
    assert is_allowed_navigation("https://example.com") is False
    try:
        ensure_click_allowed("assessment_submit", user_confirmed=True)
    except ActionBlocked:
        pass
    else:
        raise AssertionError("assessment submit must stay manual")
    try:
        ensure_click_allowed("next", user_confirmed=False)
    except ActionBlocked:
        pass
    else:
        raise AssertionError("next requires confirmation")
