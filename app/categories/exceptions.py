class CategoryError(Exception):
    """Base class for category application errors."""


class CategoryNotFoundError(CategoryError):
    """Raised when a category does not exist for the current user."""


class CategoryAlreadyExistsError(CategoryError):
    """Raised when a user already has a category with the same name."""


class CategoryTypeChangeNotAllowedError(CategoryError):
    """Raised when changing a category type that transactions still reference."""
