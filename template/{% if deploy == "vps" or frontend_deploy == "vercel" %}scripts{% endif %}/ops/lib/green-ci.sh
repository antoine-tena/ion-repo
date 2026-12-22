# shellcheck shell=bash
# Refuses to deploy a commit whose CI is not green: a commit with failing tests could reach
# production. Two verdicts count, the first green one is enough:
# - that of `ion repo ci <sha>`, the CI of ci.yml replayed on a workstation (git note refs/notes/ci,
#   pushed to origin): the only verdict of a repo whose GitHub CI does not run;
# - that of the GitHub CI (workflow CI_WORKFLOW).
# The release commit of `main` (--no-ff merge of `release/vX.Y.Z`, skill /repo:release) holds exactly
# the files of the release: the green verdict of the release counts for it.
# SKIP_CI=1 overrides it, in an emergency.
#
# Usage: . scripts/ops/lib/green-ci.sh ; ci_is_green <sha>
# Settings: CI_WORKFLOW (default ci.yml), SKIP_CI=1
ci_is_green() {
  local sha="$1" note conclusion release match match_sha
  if [ "${SKIP_CI:-${SAUTER_CI:-0}}" = 1 ]; then
    echo "WARNING: CI check skipped (SKIP_CI=1)." >&2
    return 0
  fi
  note="$(kiln_ci_verdict "$sha")"
  # A commit's own red verdict stands: another commit's green one only answers for one never replayed.
  if [ "$note" = "never replayed" ] && match="$(same_tree_verdict "$sha")"; then
    match_sha="${match%%$'\n'*}"
    note="${match#*$'\n'}"
    echo "Same tree as ${match_sha:0:8}:"
  fi
  if is_success "$note"; then
    echo "CI replayed by ion repo ci, green for ${sha:0:8}:"
    sed -n '2,$s/^/  /p' <<< "$note"
    return 0
  fi
  if command -v gh > /dev/null; then
    conclusion="$(gh_conclusion "$sha")"
    if [ "$conclusion" != success ] && release="$(same_release "$sha")"; then
      conclusion="$(gh_conclusion "$release")"
      [ "$conclusion" = success ] && echo "Release merge: same files as release ${release:0:8}."
    fi
  else
    conclusion="gh missing"
  fi
  if [ "$conclusion" = success ]; then
    echo "GitHub CI green for ${sha:0:8}."
    return 0
  fi
  echo "CI of ${sha:0:8}: GitHub \"$conclusion\", ion repo ci \"${note%%$'\n'*}\"." >&2
  [ -n "$note" ] && sed -n '2,$s/^/  /p' <<< "$note" >&2
  echo "Run \`ion repo ci ${sha:0:12}\` (the CI replayed on this machine), or SKIP_CI=1 in an emergency." >&2
  return 1
}

gh_conclusion() {
  local sha="$1" runs
  runs="$(gh run list --commit "$sha" --workflow "${CI_WORKFLOW:-ci.yml}" --json status,conclusion --limit 1 2> /dev/null || echo '[]')"
  python3 -c '
import json, sys
runs = json.load(sys.stdin)
print((runs[0]["conclusion"] or runs[0]["status"]) if runs else "no run")
' <<< "$runs"
}

# First line of a successful ion repo ci note (earlier `kiln ci` and French wording included).
is_success() {
  local first="${1%%$'\n'*}"
  [ "$first" = "ion-repo ci: success" ] || [ "$first" = "kiln ci: success" ] || [ "$first" = "kiln ci : succès" ]
}

# ion repo ci's note on the commit: origin's when it says success, else the local one, else
# "never replayed".
kiln_ci_verdict() {
  local sha="$1" ref note
  git fetch -q origin "+refs/notes/ci:refs/notes/ci-origin" 2> /dev/null || true
  for ref in ci-origin ci; do
    note="$(git notes --ref="$ref" show "$sha" 2> /dev/null || true)"
    if is_success "$note"; then
      printf '%s\n' "$note"
      return 0
    fi
  done
  note="$(git notes --ref=ci show "$sha" 2> /dev/null || git notes --ref=ci-origin show "$sha" 2> /dev/null || echo "never replayed")"
  printf '%s\n' "$note"
}

# Any commit with the same git tree that already has a green `ion repo ci` note.
same_tree_verdict() {
  local sha="$1" tree ref _note_sha obj note
  tree="$(git rev-parse -q --verify "$sha^{tree}" 2> /dev/null)" || return 1
  for ref in ci-origin ci; do
    while read -r _note_sha obj; do
      [ -n "$obj" ] || continue
      [ "$(git rev-parse -q --verify "$obj^{tree}" 2> /dev/null)" = "$tree" ] || continue
      note="$(git notes --ref="$ref" show "$obj" 2> /dev/null || true)"
      if is_success "$note"; then
        printf '%s\n%s\n' "$obj" "$note"
        return 0
      fi
    done < <(git notes --ref="$ref" list 2> /dev/null || true)
  done
  return 1
}

# Second parent of a merge commit that brings nothing but it (same tree); fails otherwise. That is
# the merge of a release into `main`.
same_release() {
  local sha="$1" parent
  parent="$(git rev-parse -q --verify "$sha^2" 2> /dev/null)" || return 1
  [ "$(git rev-parse "$sha^{tree}")" = "$(git rev-parse "$parent^{tree}")" ] || return 1
  printf '%s\n' "$parent"
}
