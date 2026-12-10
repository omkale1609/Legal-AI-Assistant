
import secrets

from pwdlib import PasswordHash


# ==========================================
# PASSWORD HASHING
# ==========================================

password_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """
    Convert a plain-text password into a secure hash.
    """

    if not password or len(password) < 8:
        raise ValueError(
            "Password must contain at least 8 characters."
        )

    return password_hasher.hash(password)


def verify_password(
    plain_password: str,
    hashed_password: str
) -> bool:
    """
    Verify a login password against its stored hash.
    """

    if not plain_password or not hashed_password:
        return False

    try:
        return password_hasher.verify(
            plain_password,
            hashed_password
        )

    except Exception:
        return False


# ==========================================
# SESSION TOKEN GENERATION
# ==========================================

def generate_session_token() -> str:
    """
    Generate a cryptographically secure random token.
    """

    return secrets.token_urlsafe(32)


# ==========================================
# CSRF TOKEN GENERATION
# ==========================================

def generate_csrf_token() -> str:
    """
    Generate a token for protecting form submissions.
    """

    return secrets.token_urlsafe(32)
