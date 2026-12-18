# DeepMind Autopilot

A local Windows desktop study assistant for the **Google DeepMind: AI Research Foundations** course.

- Course: https://www.skills.google/paths/3135
- Official labs: https://github.com/google-deepmind/ai-foundations

DeepMind Autopilot extracts visible page content, creates study summaries and MCQ
reviews, plans local lab tasks, and records progress. It deliberately leaves Google
sign-in, required learning interactions, assessment submission, and scored cloud-lab
actions to the learner.

## Safety and control

- The browser uses a persistent local Chrome profile.
- The app never types Google credentials or bypasses authentication.
- MCQ suggestions are review-only; the app never submits an assessment.
- Restricted cloud/challenge labs receive conceptual guidance only.
- Local code is safety-scanned and executes only after explicit confirmation.
- Completion is stored only after a real progress marker is found on a captured page.
- API keys are read from `.env` and redacted from logs.

## Requirements

- Windows 10/11
- Python 3.11 or newer
- Google Chrome (recommended) or Playwright Chromium
- A Gemini API key for AI features

## Install and run

```bat
py -3 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m playwright install chromium
copy .env.example .env
```

Edit `.env`, set `GEMINI_API_KEY`, and run:

```bat
START.bat
```

You can also run `py -3 run.py`. Use `STOP.bat` to stop the process recorded by
`.autopilot.pid`.

## Application pages

- **Dashboard**: run state, progress counts, current activity, errors.
- **Browser**: connect Chrome, open allowed URLs, capture text/screenshots, and
  confirm only safe next/previous navigation.
- **Reading**: summarize extracted text with definitions and revision notes.
- **MCQ**: review all extracted options and confidence; never submit.
- **Lab**: split instructions, plan code, append study cells to a notebook, and
  execute reviewed code in a short-lived local directory.
- **Progress**: inspect SQLite activity states and timestamps.
- **Logs**: inspect redacted application records.
- **Settings**: configure Gemini, browser, timeout, and local lab repository.

## Local data

The application writes only under the project directory:

- `data/progress.sqlite3`
- `data/chrome-profile/`
- `data/sandbox/`
- `data/screenshots/`
- `logs/autopilot.log`
- `data/study_notebook.ipynb`

For official notebook context, clone the official repository and set
`LABS_REPO_PATH` to that clone. The app reads notebook text but does not copy the
official repository into its source.

## Tests

```bat
.venv\Scripts\python -m pytest
```

The tests cover parsing, browser session delegation, Gemini JSON/retries,
database transitions, reading/MCQ agents, local safety, and notebook I/O.

## Windows executable

From a Windows terminal:

```bat
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m PyInstaller --noconsole --onefile --name DeepMindAutopilot ^
  --collect-all customtkinter ^
  --add-data ".env.example;." ^
  run.py
```

The executable is created at `dist\DeepMindAutopilot.exe`. Copy `.env.example`
to `.env` beside the executable and add your key. The app stores runtime data
beside the executable when packaged.

PyInstaller does not include a Chrome browser. Install Google Chrome on the
target machine, or install Playwright Chromium with:

```bat
DeepMindAutopilot.exe
```

The browser connection page reports a clear install error if neither browser is
available.
