class UserNotFoundError(Exception):
    """Raised when a requested user does not exist."""


class UserConflictError(Exception):
    """Raised when updated user fields conflict with an existing user."""


class UserValidationError(Exception):
    """Raised when a profile update violates a field combination rule."""
