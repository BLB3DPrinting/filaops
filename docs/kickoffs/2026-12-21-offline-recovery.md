# Offline administrator recovery

Owner scope, 21 December 2026

Require separate authorization for console recovery and preserve the owner's approval and merge role.

FIX MODE. Keep the public recovery route closed without mail. Separate application
roles from server access. Work on a feature branch. No release or deployment.

1. Add nullable enrollment and session fields with a reversible schema migration.
2. Require both an authenticated enrollment and possession of a single-use code.
   Limit recovery to the server terminal. Record events without secrets.
3. Invalidate existing access, refresh and pending reset credentials atomically.
4. Test replay, expiry, wrong role, rollback and compatibility without enrollment.
5. Document operator controls and record tests. Hold release for the separate
   workstation, upgrade, financial and inventory checks.
