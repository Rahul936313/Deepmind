"""Application errors."""


class AutopilotError(Exception):
    """Base error for recoverable application failures."""


class StopRequested(AutopilotError):
    """The user stopped the current run."""


class ConfirmationRequired(AutopilotError):
    """An action needs an explicit user confirmation."""


class ActionBlocked(AutopilotError):
    """The action would bypass authentication, an assessment, or a cloud lab."""


class BrowserError(AutopilotError):
    """The browser could not complete a requested action."""


class SessionInterrupted(BrowserError):
    """The browser session closed or navigation was interrupted."""


class LoginRequired(BrowserError):
    """Google Skills is showing a sign-in page. The user must log in manually."""


class GeminiError(AutopilotError):
    """The Gemini request failed or returned unusable output."""


class RateLimitError(GeminiError):
    """Gemini rate-limited the request after retries."""


class VerificationError(AutopilotError):
    """Completion was refused because progress was not verified."""


class UnsafeCodeError(AutopilotError):
    """Generated or pasted code failed the local safety scan."""


class RestrictedEnvironmentError(AutopilotError):
    """The page is a scored cloud lab and will not be automated."""
