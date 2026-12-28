"""Upgrade legacy password hashes without overwriting a concurrent reset."""
from sqlalchemy.orm import Session

from app.core.security import hash_password, needs_rehash, verify_password
from app.models.user import User


def upgrade_login_hash(db: Session, user: User, password: str) -> bool:
    """Reject a changed password without overwriting a concurrent hash upgrade."""
    original = user.password_hash
    if not needs_rehash(password, original):
        return True
    # Select the column itself to bypass the session's cached User object.
    current = db.query(User.password_hash).filter(User.id == user.id).with_for_update().scalar()
    if current != original:
        return bool(current) and verify_password(password, current)
    user.password_hash = hash_password(password)
    return True
