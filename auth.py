import hashlib
import os
import hmac

from server.database import Database


class AuthError(Exception):
    pass


HASH_ITERATIONS = 200_000
SALT_BYTES = 16


def hash_password(password: str, salt: bytes) -> str:
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        HASH_ITERATIONS,
    )
    return digest.hex()


class AuthService:
    def __init__(self, db: Database):
        self.db = db

    def register(self, username: str, password: str) -> bool:
        username = username.strip()
        if not username or len(username) < 3:
            raise AuthError("Username must be at least 3 characters")
        if not password or len(password) < 6:
            raise AuthError("Password must be at least 6 characters")
        if self.db.get_user(username) is not None:
            raise AuthError("Username already exists")

        salt = os.urandom(SALT_BYTES)
        password_hash = hash_password(password, salt)
        created = self.db.create_user(username, password_hash, salt.hex())
        if not created:
            raise AuthError("Registration failed")
        return True

    def login(self, username: str, password: str) -> bool:
        username = username.strip()
        user = self.db.get_user(username)
        if user is None:
            raise AuthError("Invalid username or password")

        salt = bytes.fromhex(user["salt"])
        computed = hash_password(password, salt)

        if not hmac.compare_digest(computed, user["password_hash"]):
            raise AuthError("Invalid username or password")

        return True






# What ?
#   I took care of registration and authentication. No user password is
#   stored in plain text; each user is assigned a unique salt value,
#   and a SHA-256 hash is stored of the user salt concatenated with
#   his/her password.

# Why ?
#   A unique salt value was assigned to each user so that even when
#   two users had the same password, their hashes would be different;
#   hence, a stolen database could not be attacked with precomputed
#   values. I always returned the same error message if either the user
#   didn't exist or entered an incorrect password.

# Methods ?
#   register - validation, salting/hashing and creation of the account
#   login    - hashing the provided password and comparison
