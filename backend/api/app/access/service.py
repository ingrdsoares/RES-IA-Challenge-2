from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.access.models import Account, AuthSession
from app.security import digest, token

hasher = PasswordHasher()
_dummy_hash = hasher.hash(token())


@dataclass
class SessionGrant:
    account: Account
    token: str
    csrf: str


def register(email: str, password: str, db: Session) -> Account:
    account = Account(email=email, password_hash=hasher.hash(password))
    db.add(account)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Não foi possível cadastrar este e-mail") from None
    return account


def issue_session(account: Account, db: Session, hours: int = 24) -> SessionGrant:
    session_token, csrf = token(), token()
    db.add(
        AuthSession(
            token_hash=digest(session_token),
            account_id=account.id,
            csrf_hash=digest(csrf),
            expires_at=datetime.now(UTC) + timedelta(hours=hours),
        )
    )
    db.commit()
    return SessionGrant(account, session_token, csrf)


def login(email: str, password: str, db: Session) -> SessionGrant:
    account = db.scalar(select(Account).where(Account.email == email).with_for_update())
    try:
        hasher.verify(account.password_hash if account else _dummy_hash, password)
    except VerificationError:
        raise HTTPException(401, "Credenciais inválidas") from None
    if account is None:
        raise HTTPException(401, "Credenciais inválidas")
    if hasher.check_needs_rehash(account.password_hash):
        account.password_hash = hasher.hash(password)
    return issue_session(account, db)


RESET_MINUTES = 30


def request_reset(email: str, db: Session) -> str | None:
    account = db.scalar(select(Account).where(Account.email == email).with_for_update())
    if account is None:
        return None
    secret = token()
    account.reset_token_hash = digest(secret)
    account.reset_expires_at = datetime.now(UTC) + timedelta(minutes=RESET_MINUTES)
    db.commit()
    return secret


def reset_account(secret: str, db: Session, lock: bool = False) -> Account:
    query = select(Account).where(Account.reset_token_hash == digest(secret))
    account = db.scalar(query.with_for_update() if lock else query)
    if not account or not account.reset_expires_at or account.reset_expires_at <= datetime.now(UTC):
        raise HTTPException(400, "O link expirou ou já foi usado. Solicite um novo link.")
    return account


def reset_password(secret: str, password: str, db: Session):
    account = reset_account(secret, db, lock=True)
    account.password_hash = hasher.hash(password)
    account.reset_token_hash = None
    account.reset_expires_at = None
    db.execute(delete(AuthSession).where(AuthSession.account_id == account.id))
    db.commit()
