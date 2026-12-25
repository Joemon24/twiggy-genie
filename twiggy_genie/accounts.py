"""Account services shared by REST and MCP. Only one-way hashes persist."""

import hashlib
import secrets
import threading
import time

from pwdlib import PasswordHash
from sqlalchemy import select

from twiggy_genie.database import Database
from twiggy_genie.models import AccessSession, Profile, User
from twiggy_genie.schemas import ProfileInput, ProfileOutput

PASSWORDS = PasswordHash.recommended()
_hash_slots = threading.BoundedSemaphore(2)


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def hash_password(password: str) -> str:
    with _hash_slots:
        return PASSWORDS.hash(password)


def verify_password(password: str, encoded: str | None) -> bool:
    with _hash_slots:
        if encoded is None:
            # Spend the password-hash work for unknown accounts too; no hash is persisted.
            PASSWORDS.hash(password)
            return False
        return PASSWORDS.verify(password, encoded)


def issue_token(session, user_id: str, ttl: int = 86400) -> str:
    token = secrets.token_urlsafe(32)
    session.add(AccessSession(
        token_sha256=token_digest(token), user_id=user_id,
        expires_at=int(time.time()) + ttl,
    ))
    return token


def create_account(
    database: Database, profile: ProfileInput, *, email: str | None = None,
    password: str | None = None, ttl: int = 86400,
) -> tuple[str, str]:
    encoded = hash_password(password) if password is not None else None
    with database.transaction() as session:
        user = User(email=email, password_hash=encoded, is_eval=email is None)
        session.add(user)
        session.flush()
        session.add(Profile(user_id=user.id, **profile.database_values()))
        token = issue_token(session, user.id, ttl)
        return user.id, token


def login(database: Database, email: str, password: str, ttl: int = 86400) -> str | None:
    with database.transaction() as session:
        user = session.scalar(select(User).where(User.email == email))
        if not verify_password(password, user.password_hash if user else None):
            return None
        return issue_token(session, user.id, ttl)


def resolve_session(database: Database, token: str) -> AccessSession | None:
    if not 32 <= len(token) <= 256:
        return None
    with database.session() as session:
        record = session.get(AccessSession, token_digest(token))
        if record is None or record.revoked or record.expires_at <= time.time():
            return None
        return record


def read_profile(database: Database, user_id: str) -> ProfileOutput:
    with database.session() as session:
        profile = session.get(Profile, user_id)
        if profile is None:
            raise LookupError("Profile unavailable")
        return ProfileOutput.model_validate({
            key: getattr(profile, key) for key in ProfileOutput.model_fields
        })
