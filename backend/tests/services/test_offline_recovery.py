"""Exercise recovery only against the disposable test database."""
import secrets
from datetime import datetime, timedelta, timezone

import pytest

from app.core.security import (
    create_access_token, create_refresh_token, hash_password, verify_password,
    matches_session_epoch,
)
from app.models.user import User, RefreshToken, PasswordResetRequest
from app.services.offline_recovery import RecoveryDenied, enroll, recover


def secret():
    return "T7!" + secrets.token_hex(16) + "z"


@pytest.fixture
def owner(db):
    pw = secret()
    user = User(email=secrets.token_hex(8) + "@example.com",
                password_hash=hash_password(pw), status="active", account_type="admin")
    db.add(user)
    db.flush()
    return user, pw


def test_consume_and_revoke(db, owner, caplog):
    user, pw = owner
    uid, email = user.id, user.email
    expiry = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=1)
    db.add(RefreshToken(user_id=uid, token_hash=secret(), expires_at=expiry))
    for status in ("approved", "pending"):
        db.add(PasswordResetRequest(user_id=uid, token=secret(), approval_token=secret(),
                                    expires_at=expiry, status=status))
    old = [issue(uid) for issue in (create_access_token, create_refresh_token)]
    code = enroll(db, email, pw)
    assert code != user.recovery_digest
    new = secret()
    recover(db, email, code, new)
    db.expire_all()
    assert user.offline_recovered_at and not user.recovery_digest
    assert verify_password(new, user.password_hash)
    assert not db.query(RefreshToken).filter_by(user_id=uid, revoked=False).count()
    assert db.query(PasswordResetRequest).filter_by(user_id=uid, status="expired").count() == 2
    for token in old:
        assert not matches_session_epoch(token, user.session_epoch)
    assert matches_session_epoch(create_access_token(uid, session_epoch=user.session_epoch),
                                 user.session_epoch)
    with pytest.raises(RecoveryDenied):
        recover(db, email, code, secret())
    assert all(value not in caplog.text for value in (pw, code, new))


@pytest.mark.parametrize("case", ["wrong", "expired", "rotated", "disabled", "operator",
                                  "changed", "weak", "same"])
def test_denied(db, owner, case):
    user, pw = owner
    code = enroll(db, user.email, pw)
    new = secret()
    if case == "wrong":
        code = secret()
    elif case == "expired":
        user.recovery_expires_at = datetime(2000, 1, 1)
    elif case == "rotated":
        enroll(db, user.email, pw)
    elif case == "disabled":
        user.status = "inactive"
    elif case == "operator":
        user.account_type = "operator"
    elif case == "changed":
        user.password_hash = hash_password(secret())
    elif case == "weak":
        new = "weak"
    elif case == "same":
        new = pw
    db.flush()
    before = user.password_hash
    with pytest.raises(RecoveryDenied):
        recover(db, user.email, code, new)
    assert user.password_hash == before and not user.session_epoch


def test_enrollment_requires_password(db, owner):
    user, _ = owner
    with pytest.raises(RecoveryDenied):
        enroll(db, user.email, secret())
    assert not user.recovery_digest


def test_rollback_preserves_code(db, owner, monkeypatch):
    user, pw = owner
    email = user.email
    code = enroll(db, email, pw)
    def fail():
        raise RuntimeError("commit failed")
    with monkeypatch.context() as m:
        m.setattr(db, "commit", fail)
        with pytest.raises(RuntimeError):
            recover(db, email, code, secret())
    db.rollback()
    assert verify_password(pw, user.password_hash)
    recover(db, email, code, secret())


def test_http_sessions_after_recovery(db, owner, unauthed_client):
    client = unauthed_client
    user, current = owner
    email = user.email
    code = enroll(db, email, current)
    base = "/api/v1/auth"

    def sign_in(password):
        client.cookies.clear()
        reply = client.post(base + "/login", data={"username": email, "password": password})
        assert reply.status_code == 200
        return tuple(reply.cookies.get(key) or reply.json()[key]
                     for key in ("access_token", "refresh_token"))

    def profile(token):
        client.cookies.clear()
        return client.get(base + "/me", headers={"Authorization": "Bearer " + token})

    old, old_refresh = sign_in(current)
    assert profile(old).status_code == 200
    replacement = secret()
    recover(db, email, code, replacement)
    assert profile(old).status_code == 401
    assert client.post(base + "/refresh", json={"refresh_token": old_refresh}).status_code == 401
    access, refresh = sign_in(replacement)
    assert profile(access).status_code == 200
    renewed = client.post(base + "/refresh", json={"refresh_token": refresh})
    assert renewed.status_code == 200
    token = renewed.cookies.get("access_token") or renewed.json()["access_token"]
    assert profile(token).status_code == 200


def test_console_requires_terminal(monkeypatch):
    from scripts import admin_recovery

    monkeypatch.setattr("sys.argv", ["admin_recovery", "recover"])
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    with pytest.raises(SystemExit) as stop:
        admin_recovery.main()
    assert stop.value.code == 2


def test_enrollment_survives_legacy_login(db, owner):
    import bcrypt
    from app.core.security import needs_rehash
    from app.services.login_password import upgrade_login_hash

    user, password = owner
    user.password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    db.flush()
    code = enroll(db, user.email, password)
    assert not needs_rehash(password, user.password_hash)
    assert upgrade_login_hash(db, user, password)
    recover(db, user.email, code, secret())


@pytest.mark.parametrize("same_password", [False, True])
def test_stale_login_respects_concurrent_hash(db, owner, same_password):
    import bcrypt
    from app.services.login_password import upgrade_login_hash

    user, password = owner
    user.password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    db.flush()
    replacement = hash_password(password if same_password else secret())
    db.query(User).filter_by(id=user.id).update(
        {"password_hash": replacement}, synchronize_session=False
    )
    assert upgrade_login_hash(db, user, password) is same_password
    db.flush()
    db.refresh(user)
    assert user.password_hash == replacement


@pytest.fixture
def committed_owner(db):
    """Independent PostgreSQL sessions need a committed, disposable account."""
    from sqlalchemy.orm import Session

    engine = db.get_bind().engine
    if engine.dialect.name != "postgresql":
        pytest.skip("Requires PostgreSQL row locks")
    email = secrets.token_hex(12) + "@example.com"
    pw = secret()
    with Session(engine) as setup:
        user = User(email=email, password_hash=hash_password(pw),
                    status="active", account_type="admin")
        setup.add(user)
        setup.flush()
        uid = user.id
        code = enroll(setup, email, pw)
    try:
        yield engine, uid, email, code
    finally:
        with Session(engine) as cleanup:
            cleanup.query(PasswordResetRequest).filter_by(user_id=uid).delete()
            cleanup.query(User).filter_by(id=uid).delete()
            cleanup.commit()


def test_concurrent_recovery_consumes_code_once(committed_owner):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from sqlalchemy import event
    from sqlalchemy.orm import Session

    engine, uid, email, code = committed_owner
    ready = Barrier(2, timeout=15)

    def attempt(password):
        with Session(engine) as session:
            # Both transactions reach their first SQL statement before either proceeds.
            event.listen(session.connection(), "before_cursor_execute",
                         lambda *args: ready.wait(), once=True)
            try:
                recover(session, email, code, password)
                return password
            except RecoveryDenied:
                return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, [secret(), secret()]))
    assert results.count(None) == 1
    with Session(engine) as check:
        user = check.get(User, uid)
        assert user.recovery_digest is None
        assert verify_password(next(p for p in results if p), user.password_hash)


def test_recovery_before_completion_lock_expires_approved_reset(committed_owner):
    import asyncio

    from fastapi import HTTPException
    from sqlalchemy import event
    from sqlalchemy.orm import Session

    from app.api.v1.endpoints.auth import complete_password_reset
    from app.schemas.auth import PasswordResetComplete

    engine, uid, email, code = committed_owner
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    token, new_password = secret(), secret()
    with Session(engine) as setup:
        setup.add(PasswordResetRequest(user_id=uid, token=token, approval_token=secret(),
                                       status="approved", approved_at=now,
                                       expires_at=now + timedelta(minutes=30)))
        setup.commit()

    with Session(engine) as completion:
        # Retain stale ORM state while a second transaction commits recovery.
        stale = completion.query(PasswordResetRequest).filter_by(token=token).one()
        assert stale.status == "approved"
        with Session(engine) as console:
            recover(console, email, code, new_password)
        locks = []

        def record_locks(conn, cursor, statement, params, context, many):
            if "FOR UPDATE" in statement:
                locks.append(statement)

        event.listen(completion.connection(), "before_cursor_execute", record_locks)
        data = PasswordResetComplete(token=token, new_password=secret())
        with pytest.raises(HTTPException) as denied:
            asyncio.run(complete_password_reset(data, completion))
        assert denied.value.status_code == 400
        assert len(locks) >= 2
        assert User.__tablename__ in locks[0]
        assert PasswordResetRequest.__tablename__ in locks[1]
    with Session(engine) as check:
        assert check.query(PasswordResetRequest).filter_by(token=token).one().status == "expired"
        assert verify_password(new_password, check.get(User, uid).password_hash)
