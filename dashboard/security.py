"""Small, dependency-free helpers for protecting the read-only dashboard."""

import base64
import binascii
import hmac


def verify_basic_authorization(header, username, password):
    """Return False for a bad credential and None when credentials are unset."""
    if not username or not password or len(password) < 16:
        return None
    if not header:
        return False
    scheme, separator, encoded = header.partition(" ")
    if scheme.lower() != "basic" or not separator:
        return False
    try:
        decoded = base64.b64decode(encoded, validate=True).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError, ValueError):
        return False
    supplied_user, separator, supplied_password = decoded.partition(":")
    if not separator:
        return False
    user_valid = hmac.compare_digest(
        supplied_user.encode("utf-8"),
        username.encode("utf-8"),
    )
    password_valid = hmac.compare_digest(
        supplied_password.encode("utf-8"),
        password.encode("utf-8"),
    )
    return user_valid and password_valid
