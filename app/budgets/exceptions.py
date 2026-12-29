class BudgetError(Exception):
    """Base class for budget application errors."""


class BudgetNotFoundError(BudgetError):
    """Raised when a budget does not exist for the current user."""


class BudgetAlreadyExistsError(BudgetError):
    """Raised when a budget already exists for the category and month."""


class BudgetCategoryNotFoundError(BudgetError):
    """Raised when a referenced category does not exist for the current user."""


class BudgetCategoryTypeMismatchError(BudgetError):
    """Raised when a budget references a non-expense category."""


class InvalidBudgetMonthError(BudgetError):
    """Raised when a budget month filter is not in YYYY-MM format."""
