class NotificationError(Exception):
    """Base class for notification application errors."""


class NotificationNotFoundError(NotificationError):
    """Raised when a notification does not exist for the current user."""
