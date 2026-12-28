class TransactionError(Exception):
    """Base class for transaction application errors."""


class TransactionNotFoundError(TransactionError):
    """Raised when a transaction does not exist for the current user."""


class TransactionCategoryNotFoundError(TransactionError):
    """Raised when a referenced category does not exist for the current user."""


class TransactionCategoryTypeMismatchError(TransactionError):
    """Raised when a category type does not match the transaction type."""


class InvalidTransactionDateRangeError(TransactionError):
    """Raised when a list filter has date_from after date_to."""


class InvalidTransactionAmountRangeError(TransactionError):
    """Raised when a list filter has min_amount greater than max_amount."""
