#!/usr/bin/env bash
# Warms a new worktree's Python tool caches from the main tree's: `.mypy_cache` and `.ruff_cache`,
# so its first `ion repo check` does not start cold (annski: mypy 32 s -> 3 s).
# A folder's caches are copied only when the tracked files that decide their result (tool versions
# through the lockfiles, tool configs) are identical in the main tree and in the worktree;
# otherwise that folder starts cold. The tools also key their entries by file content and
# configuration, so this is a second guard against a stale result.
# Not copied, measured without gain: ESLint's cache (its file name and entries carry the absolute
# path of the tree) and the front's `*.tsbuildinfo` (no faster than a cold typecheck).
# Usage: warm-caches.sh <worktree>
set -euo pipefail
worktree="$(cd "$1" && pwd)"
main_tree="$(dirname "$(git -C "$worktree" rev-parse --path-format=absolute --git-common-dir)")"
[ "$worktree" != "$main_tree" ] || exit 0

config_hash() { # <tree> <folder>: hash of the tracked files deciding the caches of one folder
  (cd "$1/$2" && git ls-files -z -- 'uv.lock' 'pyproject.toml' 'ruff.toml' '.ruff.toml' \
      'mypy.ini' 'charter.toml' \
    | sort -z | xargs -0 -r sha256sum | sha256sum)
}

# Cache folders of the main tree (never inside installs or other worktrees).
caches="$(cd "$main_tree" && find . \( -path ./.claude -o -name node_modules -o -name .venv -o -name .git \) -prune \
  -o -type d \( -name .mypy_cache -o -name .ruff_cache \) -print -prune 2>/dev/null || true)"

copied=0
while read -r rel; do
  [ -n "$rel" ] || continue
  folder="$(dirname "$rel")"
  [ -d "$worktree/$folder" ] && [ ! -e "$worktree/$rel" ] || continue
  if [ "$(config_hash "$main_tree" "$folder")" != "$(config_hash "$worktree" "$folder")" ]; then
    echo "caches cold (config or lockfile differs): $folder"
    continue
  fi
  cp -a "$main_tree/$rel" "$worktree/$rel"
  copied=$((copied + 1))
  echo "cache warmed: $rel"
done <<< "$caches"
echo "caches warmed: $copied"
