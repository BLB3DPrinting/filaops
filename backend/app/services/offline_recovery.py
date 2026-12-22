"""Server-console recovery. No HTTP handlers or fallback credentials."""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.security import hash_password, needs_rehash, validate_password_strength, verify_password
from app.models.user import PasswordResetRequest, RefreshToken, User

from app.logging_config import audit_log


class RecoveryDenied(Exception):
    """Do not reveal account status or key material to the terminal."""


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _lock(db: Session, email: str) -> User:
    user = (db.query(User).filter_by(email=email, status="active", account_type="admin")
            .populate_existing().with_for_update().one_or_none())
    if user is None:
        raise RecoveryDenied
    return user


def _digest(user: User, code: str) -> str:
    # Password or email changes invalidate enrollment. Only the verifier persists.
    context = f"offline-v1:{user.id}:{user.email}:{user.password_hash}"
    return hmac.new(code.encode(), context.encode(), hashlib.sha256).hexdigest()


def enroll(db: Session, email: str, password: str) -> str:
    user = _lock(db, email)
    if not verify_password(password, user.password_hash):
        raise RecoveryDenied
    # Bind to the permanent hash while holding the account lock.
    if needs_rehash(password, user.password_hash):
        user.password_hash = hash_password(password)
    code = secrets.token_urlsafe(32)
    user.recovery_digest = _digest(user, code)
    user.recovery_expires_at = _now() + timedelta(days=365)
    uid = user.id
    db.commit()
    audit_log("OFFLINE_RECOVERY_ENROLLED", resource_type="user", resource_id=uid)
    return code


def recover(db: Session, email: str, code: str, password: str) -> None:
    user = _lock(db, email)
    now = _now()
    if (not user.recovery_digest or not user.recovery_expires_at
            or user.recovery_expires_at <= now
            or not hmac.compare_digest(user.recovery_digest, _digest(user, code))):
        raise RecoveryDenied
    if (len(password) > 100 or not validate_password_strength(password)[0]
            or verify_password(password, user.password_hash)):
        raise RecoveryDenied
    uid = user.id
    user.password_hash = hash_password(password)
    user.recovery_digest = None
    user.recovery_expires_at = None
    user.session_epoch = secrets.token_hex(16)
    user.offline_recovered_at = now
    db.query(RefreshToken).filter_by(user_id=uid, revoked=False).update(
        {"revoked": True, "revoked_at": now}, synchronize_session=False
    )
    db.query(PasswordResetRequest).filter(
        PasswordResetRequest.user_id == uid,
        PasswordResetRequest.status.in_(["pending", "approved"]),
    ).update({"status": "expired"}, synchronize_session=False)
    db.commit()
    audit_log("OFFLINE_RECOVERY_COMPLETED", resource_type="user", resource_id=uid)
