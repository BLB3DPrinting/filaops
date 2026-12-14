# Kickoff: one-click Windows installer design note

What the owner asked for (2026-12-14): "i want it done lets use what we need
to do it". Scope: write the design note only, with no installer code.

The owner has already decided two things:

- Use a Docker Desktop bootstrapper for v1. It must not block a later native
  distributable (v2). Sketch v2, including how PRO ships inside it.
- Code-sign before any public installer. Compare an OV certificate with Azure
  Trusted Signing.

The note must cover:

- first-run secrets
- migrations before the backend starts
- the browser opening to First-Run Setup
- a clean uninstall that keeps data
- idempotent re-runs as the upgrade path

Ground it in `start-all.ps1` and `docker-compose.yml`. It feeds the "I'm not a
dev" install video.

Done looks like:

- `docs/plans/2026-12-14-one-click-installer-design.md` in a draft PR
- the owner signs off before any installer build
