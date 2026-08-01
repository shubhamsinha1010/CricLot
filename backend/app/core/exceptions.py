class AppError(Exception):
    """Base application error with a stable client-facing code."""

    def __init__(self, message: str, *, code: str = "app_error") -> None:
        self.message = message
        self.code = code
        super().__init__(message)


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found") -> None:
        super().__init__(message, code="not_found")


class ConflictError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="conflict")


class ForbiddenError(AppError):
    def __init__(self, message: str = "Forbidden") -> None:
        super().__init__(message, code="forbidden")


class ValidationAppError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="validation_error")


class AuctionRuleError(AppError):
    """Bid or lot transition rejected by auction rules."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="auction_rule")


class RateLimitError(AppError):
    def __init__(self, message: str = "Too many requests") -> None:
        super().__init__(message, code="rate_limited")
