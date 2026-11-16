class AppError(Exception):
    """A failure reported to the user."""


class StartupError(AppError):
    """The user has to fix their setup before the app can run."""


class PersistenceError(AppError):
    """A record could not be saved."""


class LLMError(AppError):
    """The AI provider did not produce a usable completion."""


class InvalidAPIKeyError(LLMError):
    """The provider rejected the API key (HTTP 401)."""
