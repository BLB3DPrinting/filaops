# Kickoff: CR-5 one-click installer design note

What the owner asked for: "here is where we are on usage, i want it done lets
use what we need to do it" (2026-12-14), passed on by the coordinator as: write
the CR-5 design note only, with no installer code.

Owner decisions that frame it:

- D6: a Docker Desktop bootstrapper for v1 that does not block a later native
  distributable (v2). Sketch v2, including how PRO ships inside it.
- D7: code-sign before any public installer. Compare OV with Azure Trusted
  Signing.

The note must cover:

- first-run secrets
- migrations before the backend starts
- the browser opening to First-Run Setup
- a clean uninstall that keeps data
- idempotent re-runs as the upgrade path

Ground it in `start-all.ps1` and `docker-compose.yml`. It feeds the "I'm not a
dev" install video.

Done looks like:

- `docs/plans/2026-12-14-one-click-installer-design.md` in a draft PR, with a
  copy in project files
- the owner signs off before any CR-5b build
