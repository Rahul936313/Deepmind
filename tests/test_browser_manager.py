from deepmind_autopilot.browser.manager import BrowserManager
from deepmind_autopilot.browser.parse import PageSnapshot
from deepmind_autopilot.utils.config import settings_from_env


class FakeSession:
    def __init__(self, settings) -> None:
        self.settings = settings

    def connect(self):
        return "Connected"

    def disconnect(self):
        return None

    def snapshot(self):
        return PageSnapshot(
            url="https://www.skills.google/paths/3135",
            title="Path",
            kind="path",
            visible_text="Course path",
        )


def test_browser_manager_thread_delegation(tmp_path) -> None:
    manager = BrowserManager(settings_from_env(tmp_path), FakeSession)
    assert manager.connect() == "Connected"
    assert manager.snapshot().title == "Path"
    manager.shutdown()
