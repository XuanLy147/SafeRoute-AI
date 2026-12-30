"""Errors of the external routing provider (OSRM)."""


class RoutingError(Exception):
    """Base exception for all routing errors."""

    def __init__(self, message: str, status_code: int = 500, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.details = details or {}


class RouteServiceError(RoutingError):
    """Generic error when the routing provider returns an error response."""


class InvalidCoordinatesError(RoutingError):
    """Raised when origin or destination coordinates are out of valid bounds."""

    def __init__(self, message: str = "Invalid coordinates provided"):
        super().__init__(message, status_code=400)


class NoRouteFoundError(RoutingError):
    """Raised when the routing provider returns no routes between origin and destination."""

    def __init__(self, message: str = "No route found between the specified origin and destination"):
        super().__init__(message, status_code=404)


class RouteServiceAuthError(RoutingError):
    """Raised when the routing provider refuses access (HTTP 401/403)."""

    def __init__(self, message: str = "The routing provider refused the request."):
        super().__init__(message, status_code=502)


class RouteServiceQuotaError(RoutingError):
    """Raised when the routing provider rate limit or quota is exceeded (HTTP 429)."""

    def __init__(self, message: str = "The routing provider's rate limit was exceeded."):
        super().__init__(message, status_code=429)


class RouteServiceTimeoutError(RoutingError):
    """Raised when the routing provider request times out."""

    def __init__(self, message: str = "Request to the routing provider timed out."):
        super().__init__(message, status_code=504)


class RouteServiceConnectionError(RoutingError):
    """Raised when network connection to the routing provider fails."""

    def __init__(self, message: str = "Could not connect to the routing provider."):
        super().__init__(message, status_code=502)
