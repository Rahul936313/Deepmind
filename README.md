# DeepMind Autopilot

Local Windows study assistant for the [Google DeepMind: AI Research Foundations](https://www.skills.google/paths/3135) path. Official lab notebooks live in [google-deepmind/ai-foundations](https://github.com/google-deepmind/ai-foundations). This app does not copy those notebooks into the project.

It reduces repetitive reading, quiz review, and local lab drafting. You still sign in, click through required course interactions, and submit assessments yourself.

## What it will not do

- Bypass Google sign-in or platform restrictions.
- Submit, grade, or auto-click assessments.
- Drive scored cloud labs, challenge labs, or the Cloud Console.
- Run local code unless you confirm that run.
- Mark an activity complete unless the captured page contains a completion marker.

## Requirements

- Windows 10 or 11
- Python 3.11 or newer
- Google Chrome for the normal browser flow
- A Gemini API key if you want summaries, quiz suggestions, or lab drafts

## Run

1. Copy `.env.example` to `.env`.
2. Put your key in `GEMINI_API_KEY`.
3. Double-click `START.bat`.

`START.bat` creates `.venv`, installs `requirements.txt` on the first run, and opens the window. `STOP.bat` closes that process.

You can also start it from a terminal:

```bat
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m playwright install chromium
.venv\Scripts\python.exe run.py
```

Chromium is only needed when Chrome itself cannot be launched. Set `BROWSER_CHANNEL=chromium` in that case.

Optional: clone the official labs repo and set `LABS_REPO_PATH` so lab prompts can quote local notebook markdown. The app does not download that repo for you.

## Using the window

1. **Settings.** Save the model and test Gemini. The key is written to `.env` and is redacted in logs.
2. **Browser.** Connect, sign in to Google in the Chrome window, then open the course path. Capture sends the visible page to the assistants. You can also paste page HTML or text into the preview and choose **Interpret preview text**.
3. **Reading, MCQ, and Lab.** Work from the captured page. Next and Previous run only after you check the confirmation box. Submit, complete, sign-in, and start-lab controls stay manual.
4. **Lab.** Review generated code before **Run confirmed code**. Output is checked in a short-lived local directory. A scored lab produces study guidance and an empty code cell.
5. **Progress.** States are pending, in progress, awaiting review, completed, and failed. Completed is stored only after verification against the captured page.

Run controls are on the dashboard and at the bottom of the sidebar: Start, Pause, Resume, and Stop.

## Tests

```bat
.venv\Scripts\python.exe -m pytest
```

The automated tests cover page parsing, blocked navigation, SQLite completion rules, Gemini retry handling, notebook reading and writing, confirmed local execution, assistant behavior with a fake model, and opening the desktop window. They do not sign in to Google or call the live Gemini API.

## Windows executable

From the project root, with the virtual environment active:

```bat
.venv\Scripts\python.exe -m pip install pyinstaller
.venv\Scripts\python.exe -m PyInstaller deepmind_autopilot.spec
```

The windowed build is `dist\DeepMindAutopilot\DeepMindAutopilot.exe`. Keep `.env` in that folder. Playwright browsers are not bundled; install Chrome, or install Chromium with `python -m playwright install chromium` and set `BROWSER_CHANNEL=chromium`.

Rebuild with `console=True` in `deepmind_autopilot.spec` if you need a console window while diagnosing a startup failure.

## Project layout

- `ui/` desktop window and pages
- `browser/` persistent Chrome session and page parsing
- `agents/` reading, quiz, and lab assistants
- `ai/` Gemini client and prompts
- `labs/` notebook IO, safety scan, and local execution
- `database/` SQLite progress
- `utils/` settings, logs, and run control
- `tests/` automated tests

## Data on this machine

`data/progress.sqlite3` stores progress. `data/chrome-profile` stores the browser profile. `logs/autopilot.log` stores redacted logs. `.env` stores the API key. Those paths are local to the project folder.
