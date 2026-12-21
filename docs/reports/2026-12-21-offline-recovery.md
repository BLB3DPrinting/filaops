Permission mode: FIX MODE

# Offline administrator recovery and server separation

Branch `codex/recovery-p0` from `00ffd2c660`. The owner authorized PR creation and retains approval and merge authority. No release, production operation or change
to the running lab occurred.

## Scope

Migration 107 adds nullable enrollment, expiry, recovery time and session
generation fields. The console requires a current administrator password to
enroll. A successful recovery rotates the session generation, consumes the
code and closes outstanding reset requests. No recovery endpoint was added.
The setup and public request pages explain recovery prerequisites. The
optional server override removes published database and backend ports.
See [operator procedure](../admin-recovery.md).

## Remaining work

Verify an upgrade using a populated 4.4.0 backup, run the complete CI suite
on the candidate, and check the HTTPS proxy and standard Windows accounts on
separate machines. Confirm private audit retention. Test real mail delivery
only with separate authorization. The optional override does not change the
default deployment. Keep inventory and revenue reconciliation open.

## Pending for the board

The private artifact interface was unavailable.

1. Security and recovery front. Branch codex/recovery-p0. State in review.
   Recovery and optional server bindings implemented locally. Targeted checks
   passed. Await automated checks and owner review.
2. CI and releases. Include migration 107, a populated upgrade rehearsal,
   isolated clean install and server override checks in candidate validation.
   Confirm the migration number is still available before merge.

## PR 1146 follow-up

The server overlay uses Compose sequence tags. Both static checks now use a
local SafeLoader subclass. Unknown tags still fail. A regression test checks
that the loader preserves published ports and leaves the global loader alone.

- Review 5007592168. Both login paths recheck the authenticated hash under
  a row lock before writing an upgrade. A stale password cannot replace a
  committed recovery. The regression simulates a newer database value.
- Review 5007592183. Enrollment upgrades a legacy hash under the existing
  row lock before binding the code. A regression covers the next login.

- Review 5007698843. Accept a concurrently upgraded password only if the
  supplied password still matches. Keep the newer hash intact in both cases.

## Checks

All tests ran against the working tree. Backend tests used isolated PostgreSQL
and the pinned Core runtime. The initial read-only mount prevented log creation.
The test runner then copied source inside the disposable container.
The frontend uses the unit configuration. The Storybook configuration did
not select the unit files. The terminal test used a disposable account.

- services/test_offline_recovery.py â€” 13 passed
- api/v1/test_password_reset_request.py â€” 61 passed
- api/v1/test_auth.py â€” 57 passed
- test_advisory_customer_purchase_order_refusal.py â€” 3 passed
- test_advisory_customer_staff_api_refusal.py â€” 26 passed
- test_advisory_ollama_url_ssrf_refusal.py â€” 15 passed
- test_advisory_placeholder_secret_key_token_refusal.py â€” 2 passed
- test_advisory_quote_payment_reset_refusal.py â€” 6 passed
- test_advisory_production_startup_guard.py â€” 2 passed
- ForgotPassword.test.jsx â€” 2 passed
- Onboarding.test.jsx â€” 17 passed
- Alembic upgrade, downgrade to 106 and upgrade to 107 â€” passed
- Terminal enrollment, recovery, replay denial and audit redaction â€” passed
- scripts/ci/check_server_compose.py â€” passed with Docker Compose 5.8.1
- Full CI, release packaging and live workstation isolation â€” pending
