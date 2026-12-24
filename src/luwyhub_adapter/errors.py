"""LuwyHub Core client exceptions."""


class CoreClientError(Exception):
    """Base exception for Core client errors."""

    def __init__(self, code: str = "UNKNOWN_ERROR", message: str = ""):
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


class AuthenticationError(CoreClientError):
    """HTTP 401 - Invalid credentials."""

    def __init__(self, message: str = "Invalid integration credentials"):
        super().__init__("AUTHENTICATION_ERROR", message)


class AuthorizationError(CoreClientError):
    """HTTP 403 - Access denied."""

    def __init__(self, message: str = "Access denied"):
        super().__init__("AUTHORIZATION_ERROR", message)


class NotFoundError(CoreClientError):
    """HTTP 404 - Resource not found."""

    def __init__(self, message: str = "Resource not found"):
        super().__init__("NOT_FOUND_ERROR", message)


class ValidationError(CoreClientError):
    """HTTP 400 - Invalid request."""

    def __init__(self, message: str = "Invalid request"):
        super().__init__("VALIDATION_ERROR", message)


class ConflictError(CoreClientError):
    """HTTP 409 - Conflict."""

    def __init__(self, message: str = "Conflict"):
        super().__init__("CONFLICT_ERROR", message)


class RateLimitError(CoreClientError):
    """HTTP 429 - Rate limited."""

    def __init__(self, message: str = "Rate limited"):
        super().__init__("RATE_LIMIT_ERROR", message)


class ServerError(CoreClientError):
    """HTTP 5xx - Server error."""

    def __init__(self, status_code: int, message: str = "Server error"):
        super().__init__("SERVER_ERROR", f"{status_code}: {message}")


class TimeoutError(CoreClientError):
    """Request timeout."""

    def __init__(self, message: str = "Request timeout"):
        super().__init__("TIMEOUT_ERROR", message)


class ConnectionError(CoreClientError):
    """Connection error."""

    def __init__(self, message: str = "Connection error"):
        super().__init__("CONNECTION_ERROR", message)


class InvalidResponseError(CoreClientError):
    """Invalid response envelope."""

    def __init__(self, message: str = "Invalid response envelope"):
        super().__init__("INVALID_RESPONSE_ERROR", message)


class ConfigError(Exception):
    """Configuration error."""

    pass
