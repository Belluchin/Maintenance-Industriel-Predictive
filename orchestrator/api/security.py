"""Environment-configured bearer-token authentication for the orchestrator API."""

import hmac
import os


ROLE_ORDER = {"viewer": 1, "operator": 2, "admin": 3}
TOKEN_ENV = {
    "admin": "API_ADMIN_TOKEN",
    "operator": "API_OPERATOR_TOKEN",
    "viewer": "API_VIEWER_TOKEN",
}
MIN_TOKEN_LENGTH = 32


class AuthenticationError(Exception):
    """Raised when a bearer token is missing or invalid."""


class AuthorizationError(Exception):
    """Raised when an authenticated role lacks the required permission."""


class AuthenticationNotConfigured(Exception):
    """Raised when no valid role tokens are configured."""


def configured_tokens(environ=None):
    """Read role tokens without retaining or logging credential values."""
    environ = os.environ if environ is None else environ
    tokens = {}
    for role, variable in TOKEN_ENV.items():
        token = environ.get(variable, "")
        if token:
            if len(token) < MIN_TOKEN_LENGTH:
                raise AuthenticationNotConfigured(
                    f"{variable} must contain at least {MIN_TOKEN_LENGTH} characters."
                )
            tokens[role] = token
    if len(set(tokens.values())) != len(tokens):
        raise AuthenticationNotConfigured("Each configured API role must use a unique token.")
    if not tokens:
        raise AuthenticationNotConfigured("No API role tokens are configured.")
    return tokens


def authenticate(authorization, required_role, tokens=None):
    """Return the matching role if its privilege level meets the requirement."""
    if required_role not in ROLE_ORDER:
        raise ValueError(f"Unknown required role: {required_role}")
    tokens = configured_tokens() if tokens is None else tokens
    if not authorization:
        raise AuthenticationError("A bearer token is required.")

    scheme, separator, supplied_token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not separator or not supplied_token:
        raise AuthenticationError("A bearer token is required.")

    matched_role = None
    for role, expected_token in tokens.items():
        if hmac.compare_digest(
            supplied_token.encode("utf-8"),
            expected_token.encode("utf-8"),
        ):
            matched_role = role
    if matched_role is None:
        raise AuthenticationError("The bearer token is invalid.")
    if ROLE_ORDER[matched_role] < ROLE_ORDER[required_role]:
        raise AuthorizationError("The bearer token does not have the required role.")
    return matched_role


def sanitize_execution_records(records):
    """Keep record shapes stable without returning exception details to clients."""
    sanitized = []
    for record in records:
        item = dict(record)
        if item.get("error"):
            item["error"] = "Execution failed. Contact an administrator."
        sanitized.append(item)
    return sanitized
