#!/usr/bin/env bash
# Blocked-strings gate.
#
# Fails when a changed file under backend/, frontend/, install/ or scripts/
# contains, in its path or its contents, a string from a list the maintainers
# keep outside this repository. CI passes the list in from a private setting;
# the list is never committed, and this script never prints a matched line.
#
# Usage:
#   scripts/ci/check-blocked-strings.sh --patterns FILE [BASE]
#       scan files changed in BASE...HEAD (default BASE: origin/main)
#   scripts/ci/check-blocked-strings.sh --patterns FILE --all
#       scan every tracked file in scope
#
# FILE holds one fixed string per line, matched case-insensitively. Blank
# lines and lines starting with # are ignored.
#
# Exit codes: 0 clean, 1 a match was found, 2 the gate could not run. It fails
# closed: a git error, an unreadable or empty list, or a selected file that
# can't be read is exit 2, never a pass.

set -euo pipefail

SCOPE_REGEX='^(backend|frontend|install|scripts)/'

usage() {
  echo "usage: $0 --patterns FILE [BASE | --all]" >&2
  exit 2
}

[ "${1:-}" = "--patterns" ] && [ -n "${2:-}" ] || usage
pattern_file="$(cd "$(dirname "$2")" 2>/dev/null && pwd)/$(basename "$2")" \
  || { echo "blocked-strings: cannot resolve list path" >&2; exit 2; }
mode="${3:-origin/main}"

if [ ! -s "$pattern_file" ]; then
  echo "blocked-strings: the list file is missing or empty" >&2
  exit 2
fi

repo_root="$(git rev-parse --show-toplevel)" || { echo "blocked-strings: not a git repository" >&2; exit 2; }
cd "$repo_root"

patterns="$(mktemp)"
files="$(mktemp)"
trap 'rm -f "$patterns" "$files"' EXIT

# awk succeeds on empty output, so any failure here is a real read error.
if ! awk '!/^[[:space:]]*(#|$)/ { sub(/[[:space:]]+$/, ""); sub(/\r$/, ""); print }' "$pattern_file" > "$patterns"; then
  echo "blocked-strings: could not read the list file" >&2
  exit 2
fi
if [ ! -s "$patterns" ]; then
  echo "blocked-strings: the list file holds no strings" >&2
  exit 2
fi

if [ "$mode" = "--all" ]; then
  git ls-files -z > "$files" || { echo "blocked-strings: git ls-files failed" >&2; exit 2; }
  echo "blocked-strings: scanning every tracked file in scope"
else
  # Added, copied, modified, renamed or type-changed files; deletions can't add text.
  git diff --name-only -z --diff-filter=ACMRT "$mode...HEAD" > "$files" \
    || { echo "blocked-strings: git diff $mode...HEAD failed" >&2; exit 2; }
  echo "blocked-strings: scanning files changed in $mode...HEAD"
fi

scanned=0
hits=0
while IFS= read -r -d '' path; do
  [[ "$path" =~ $SCOPE_REGEX ]] || continue
  scanned=$((scanned + 1))

  rc=0
  grep -q -i -F -f "$patterns" <<< "$path" || rc=$?
  if [ "$rc" -eq 0 ]; then
    echo "blocked-strings: blocked string in a file path: $path"
    hits=$((hits + 1))
  elif [ "$rc" -ne 1 ]; then
    echo "blocked-strings: could not check the path $path" >&2
    exit 2
  fi
  # A symlink's target text counts as its contents, as git stores it.
  if [ -L "$path" ]; then
    target="$(readlink "$path")" || { echo "blocked-strings: could not read the link $path" >&2; exit 2; }
    rc=0
    grep -q -i -F -f "$patterns" <<< "$target" || rc=$?
    if [ "$rc" -eq 0 ]; then
      echo "blocked-strings: blocked string in symlink target: $path"
      hits=$((hits + 1))
    elif [ "$rc" -ne 1 ]; then
      echo "blocked-strings: could not check the link $path" >&2
      exit 2
    fi
  elif [ -f "$path" ]; then
    rc=0
    matches="$(grep -n -a -i -F -f "$patterns" -- "$path")" || rc=$?
    if [ "$rc" -eq 0 ]; then
      while IFS= read -r line; do
        echo "blocked-strings: blocked string in $path:${line%%:*}"
      done <<< "$matches"
      hits=$((hits + 1))
    elif [ "$rc" -ne 1 ]; then
      echo "blocked-strings: could not read $path" >&2
      exit 2
    fi
  else
    # A selected file that is missing or not a regular file can't be scanned,
    # and a skip would read as clean. Committed deletions never get here.
    echo "blocked-strings: cannot scan $path (missing from the working tree or not a regular file)" >&2
    exit 2
  fi
done < "$files"

echo "blocked-strings: $scanned file(s) in scope scanned"
if [ "$hits" -gt 0 ]; then
  echo "blocked-strings: FAILED, $hits file(s) contain a blocked string."
  echo "Remove the string. Maintainers can say which one if it isn't obvious."
  exit 1
fi
echo "blocked-strings: clean"
