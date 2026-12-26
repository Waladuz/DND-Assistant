import re
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import compare_digest, token_urlsafe
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from sqlalchemy import case, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, sessionmaker

from .errors import VttError, invalid
from .models import AuthLimit, BrowserSession, User

SESSION_LIFETIME = timedelta(hours=12)
RATE_WINDOW = timedelta(minutes=5)
PASSWORDS = PasswordHasher(time_cost=3, memory_cost=32768, parallelism=1)
DUMMY_HASH = PASSWORDS.hash(token_urlsafe(32))
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")
USERNAME_PATTERN = re.compile(r"[a-z0-9][a-z0-9._-]{2,31}")


def now() -> datetime:
    return datetime.now(UTC)


def digest(value: str) -> str:
    return sha256(value.encode("utf-8")).hexdigest()


def valid_token(token: object) -> bool:
    return isinstance(token, str) and TOKEN_PATTERN.fullmatch(token) is not None


def csrf_for(token: str) -> str:
    return digest(f"csrf:{token}")


def valid_csrf(token: str, supplied: str) -> bool:
    return compare_digest(csrf_for(token).encode("ascii"), supplied.encode("utf-8"))


def validated_username(username: object) -> str:
    candidate = username.strip().lower() if isinstance(username, str) else ""
    if not USERNAME_PATTERN.fullmatch(candidate):
        raise invalid("Der Benutzername braucht 3 bis 32 Zeichen (a–z, 0–9, Punkt, Bindestrich, Unterstrich).")
    return candidate


def validated_password(password: object, *, minimum: int = 12) -> str:
    if isinstance(password, str) and minimum <= len(password) <= 128:
        try:
            password.encode("utf-8")
        except UnicodeEncodeError:
            pass
        else:
            return password
    raise invalid(f"Das Passwort muss zwischen {minimum} und 128 Zeichen lang sein.")


def validated_label(value: object, label: str, maximum: int) -> str:
    label_value = value.strip() if isinstance(value, str) else ""
    if not 1 <= len(label_value) <= maximum or not label_value.isprintable():
        raise invalid(f"{label} braucht 1 bis {maximum} darstellbare Zeichen.")
    return label_value


def create_user(
    db: Session, username: object, display_name: object, password: object, *, is_admin: bool = False,
) -> User:
    statement = insert(User).values(
        username=validated_username(username),
        display_name=validated_label(display_name, "Der Anzeigename", 80),
        password_hash=PASSWORDS.hash(validated_password(password)),
        is_admin=is_admin,
    )
    user = db.scalar(statement.on_conflict_do_nothing(index_elements=[User.username]).returning(User))
    if user is None:
        raise VttError(409, "username_taken", "Dieser Benutzername ist bereits vergeben.")
    return user


def enforce_rate_limit(factory: sessionmaker, bucket: str, maximum: int) -> None:
    current_time = now()
    statement = insert(AuthLimit).values(key=digest(bucket), reset_at=current_time + RATE_WINDOW, attempts=1)
    expired = AuthLimit.reset_at <= current_time
    statement = statement.on_conflict_do_update(
        index_elements=[AuthLimit.key],
        set_={
            "attempts": case((expired, 1), else_=func.least(AuthLimit.attempts + 1, maximum + 1)),
            "reset_at": case((expired, statement.excluded.reset_at), else_=AuthLimit.reset_at),
        },
    ).returning(AuthLimit.attempts, AuthLimit.reset_at)
    with factory.begin() as db:
        attempts, reset_at = db.execute(statement).one()
    if attempts > maximum:
        wait_seconds = max(1, int((reset_at - current_time).total_seconds()) + 1)
        raise VttError(429, "rate_limited", "Zu viele Versuche. Bitte warte einige Minuten.",
                       details={"retryAfter": wait_seconds})


def verify_credentials(db: Session, username: str, password: str) -> User:
    user = db.scalar(select(User).where(User.username == username))
    try:
        PASSWORDS.verify(user.password_hash if user else DUMMY_HASH, password)
    except VerificationError:
        raise VttError(401, "invalid_credentials", "Benutzername oder Passwort stimmt nicht.") from None
    if user is None:
        raise VttError(401, "invalid_credentials", "Benutzername oder Passwort stimmt nicht.")
    if PASSWORDS.check_needs_rehash(user.password_hash):
        user.password_hash = PASSWORDS.hash(password)
    return user


def start_session(db: Session, user_id: UUID) -> str:
    token = token_urlsafe(32)
    db.add(BrowserSession(token_digest=digest(token), user_id=user_id, expires_at=now() + SESSION_LIFETIME))
    return token


def authenticate(db: Session, token: str, *, lock: str | None = None) -> User | None:
    if not valid_token(token):
        return None
    statement = select(User).join(BrowserSession).where(
        BrowserSession.token_digest == digest(token),
        BrowserSession.expires_at > func.now(),
    )
    if lock is not None:
        statement = statement.with_for_update(of=BrowserSession, read=lock == "shared")
    return db.scalar(statement)


def end_session(db: Session, token: str) -> None:
    if valid_token(token):
        db.execute(delete(BrowserSession).where(BrowserSession.token_digest == digest(token)))


def session_view(user: User, token: str) -> dict:
    return {
        "user": {
            "id": str(user.id),
            "username": user.username,
            "displayName": user.display_name,
            "isAdmin": user.is_admin,
        },
        "csrfToken": csrf_for(token),
    }


def prune_auth(db: Session) -> None:
    db.execute(delete(BrowserSession).where(BrowserSession.expires_at <= now()))
    db.execute(delete(AuthLimit).where(AuthLimit.reset_at <= now()))
