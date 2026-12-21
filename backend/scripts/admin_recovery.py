"""Run with python -m scripts.admin_recovery from the backend terminal."""
import argparse
import sys
import warnings
from getpass import GetPassWarning, getpass

from app.db.session import SessionLocal
from app.logging_config import audit_log, setup_audit_logging
from app.services.offline_recovery import RecoveryDenied, enroll, recover


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["enroll", "recover"])
    action = parser.parse_args().action
    if not sys.stdin.isatty() or not sys.stdout.isatty() or not sys.stderr.isatty():
        parser.error("Use a private interactive server terminal.")
    setup_audit_logging()
    warnings.simplefilter("error", GetPassWarning)
    try:
        email = input("Administrator email: ").strip()
        with SessionLocal() as db:
            if action == "enroll":
                code = enroll(db, email, getpass("Current password: "))
                print("Save this single-use code offline. It expires in 365 days. Enroll again after changing your password or email address.")
                print(code)
            else:
                code = getpass("Recovery code: ").strip()
                password = getpass("New password: ")
                if password != getpass("Repeat password: "):
                    raise RecoveryDenied
                recover(db, email, code, password)
                print("Password changed. Sign in again and enroll a new code.")
    except (RecoveryDenied, EOFError, KeyboardInterrupt, GetPassWarning):
        audit_log("OFFLINE_RECOVERY_DENIED", details={"action": action})
        raise SystemExit("Recovery cancelled or credentials rejected.") from None
    except Exception:
        # Database exceptions can include SQL parameters. Never display them.
        raise SystemExit("Recovery could not finish. Check server health.") from None


if __name__ == "__main__":
    main()
