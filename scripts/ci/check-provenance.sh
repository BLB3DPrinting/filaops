#!/usr/bin/env bash
# Provenance gate (clean-room rule 2 of plan v4-CR; merged plan item CR-8).
#
# Fails when a changed file under backend/, frontend/, install/ or scripts/
# names a third-party fork or one of the listed LLM endpoints, in its path or
# its contents. The strings live in scripts/ci/provenance-patterns.txt, which
# the gate skips; this script holds none of them so it can be scanned too.
#
# Usage:
#   scripts/ci/check-provenance.sh [BASE]   scan files changed in BASE...HEAD
#                                           (default BASE: origin/main)
#   scripts/ci/check-provenance.sh --all    scan every tracked file in scope
#
# Exit codes: 0 clean, 1 a match was found, 2 the gate could not run. It fails
# closed: a git error or a missing or empty pattern file is exit 2, never a pass.

set -euo pipefail

PATTERN_FILE="scripts/ci/provenance-patterns.txt"
SCOPE_REGEX='^(backend|frontend|install|scripts)/'

repo_root="$(git rev-parse --show-toplevel)" || { echo "provenance: not a git repository" >&2; exit 2; }
cd "$repo_root"

if [ ! -s "$PATTERN_FILE" ]; then
  echo "provenance: pattern file $PATTERN_FILE is missing or empty" >&2
  exit 2
fi

patterns="$(mktemp)"
files="$(mktemp)"
trap 'rm -f "$patterns" "$files"' EXIT

# awk succeeds on empty output, so any failure here is a real read error.
if ! awk '!/^[[:space:]]*(#|$)/ { sub(/[[:space:]]+$/, ""); print }' "$PATTERN_FILE" > "$patterns"; then
  echo "provenance: could not read pattern file $PATTERN_FILE" >&2
  exit 2
fi
if [ ! -s "$patterns" ]; then
  echo "provenance: pattern file $PATTERN_FILE holds no patterns" >&2
  exit 2
fi

mode="${1:-origin/main}"
if [ "$mode" = "--all" ]; then
  git ls-files -z > "$files" || { echo "provenance: git ls-files failed" >&2; exit 2; }
  echo "provenance: scanning every tracked file in scope"
else
  # Added, copied, modified, renamed or type-changed files; deletions can't add text.
  git diff --name-only -z --diff-filter=ACMRT "$mode...HEAD" > "$files" \
    || { echo "provenance: git diff $mode...HEAD failed" >&2; exit 2; }
  echo "provenance: scanning files changed in $mode...HEAD"
fi

scanned=0
hits=0
while IFS= read -r -d '' path; do
  [[ "$path" =~ $SCOPE_REGEX ]] || continue
  [ "$path" = "$PATTERN_FILE" ] && continue
  scanned=$((scanned + 1))

  if printf '%s\n' "$path" | grep -q -i -F -f "$patterns"; then
    echo "provenance: blocked string in file path: $path"
    hits=$((hits + 1))
  fi
  # A symlink's target text counts as its contents, as git stores it.
  if [ -L "$path" ]; then
    if readlink "$path" | grep -q -i -F -f "$patterns"; then
      echo "provenance: blocked string in symlink target: $path"
      hits=$((hits + 1))
    fi
  elif [ -f "$path" ]; then
    rc=0
    matches="$(grep -n -a -i -F -f "$patterns" -- "$path")" || rc=$?
    if [ "$rc" -eq 0 ]; then
      while IFS= read -r line; do
        echo "provenance: blocked string in $path:${line%%:*}"
      done <<< "$matches"
      hits=$((hits + 1))
    elif [ "$rc" -ne 1 ]; then
      echo "provenance: could not read $path" >&2
      exit 2
    fi
  else
    # A selected file that is missing or not a regular file can't be scanned,
    # and a skip would read as clean. Committed deletions never get here.
    echo "provenance: cannot scan $path (missing from the working tree or not a regular file)" >&2
    exit 2
  fi
done < "$files"

echo "provenance: $scanned file(s) in scope scanned"
if [ "$hits" -gt 0 ]; then
  echo "provenance: FAILED, $hits file(s) contain a string from $PATTERN_FILE."
  echo "FilaOps is built clean-room: do not reference third-party fork code, names or endpoints."
  exit 1
fi
echo "provenance: clean"
