class AuthError(Exception):
    """Base class for authentication application errors."""


class EmailAlreadyRegisteredError(AuthError):
    """Raised when registering with an email that already exists."""


class AuthenticationError(AuthError):
    """Raised when credentials or tokens are invalid."""
