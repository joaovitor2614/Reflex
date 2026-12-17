class ReflexError(Exception):
    """Base error. The message is safe to show to the user."""

    status_code = 400


class InvalidInputError(ReflexError):
    status_code = 422


class NotFoundError(ReflexError):
    status_code = 404


class ConflictError(ReflexError):
    status_code = 409


class PayloadTooLargeError(ReflexError):
    status_code = 413
