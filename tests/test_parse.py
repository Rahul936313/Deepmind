from deepmind_autopilot.browser.parse import interpret_input, parse_page


def test_parse_mcq_and_progress() -> None:
    html = """
    <html><head><title>Quiz</title></head><body>
    <fieldset><legend>Which value is 2?</legend>
      <label><input type="radio" name="q1" value="A">One</label>
      <label><input type="radio" name="q1" value="B">Two</label>
    </fieldset>
    <p>Activity completed</p>
    </body></html>
    """
    snapshot = parse_page("https://www.skills.google/focuses/1", html)
    assert snapshot.kind == "mcq"
    assert snapshot.questions[0].prompt == "Which value is 2?"
    assert snapshot.questions[0].options[1].text == "Two"
    assert snapshot.progress.verified


def test_interpret_pasted_text() -> None:
    snapshot = interpret_input(
        "https://www.skills.google/focuses/1",
        "A short reading activity with enough content to classify. " * 2,
    )
    assert snapshot.kind == "reading"
    assert snapshot.title == "Untitled"


def test_login_detection() -> None:
    snapshot = parse_page(
        "https://accounts.google.com/",
        "",
        "Sign in with your Google Account. Email or phone.",
    )
    assert snapshot.kind == "login"
