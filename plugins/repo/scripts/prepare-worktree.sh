#!/usr/bin/env bash
# Prepares a new worktree: copies the local files ignored by git (.env, .env.local, .vercel/…) from
# the main tree, then installs the JavaScript dependencies of each lockfile.
# Python dependencies are not installed: `uv run` creates the venv on demand.
# Then warms the mypy and ruff caches from the main tree's (warm-caches.sh).
# A repo that needs more adds .claude/worktree-setup.sh, run afterwards by /repo:worktree.
set -euo pipefail
worktree="$(cd "$1" && pwd)"
main_tree="$(dirname "$(git -C "$worktree" rev-parse --path-format=absolute --git-common-dir)")"

# Ignored .env* files and Vercel project links of the main tree (except examples and node_modules), same relative path.
git -C "$main_tree" ls-files --others --ignored --exclude-standard -- '*.env' '*.env.*' '.env' '.env.*' '.vercel/*' '*/.vercel/*' \
  | { grep -vE '(^|/)node_modules/|\.(example|sample)$|^\.claude/worktrees/' || true; } \
  | while read -r f; do
      # A repository nested in an ignored folder is listed as a directory, whatever the patterns.
      [ -f "$main_tree/$f" ] || continue
      mkdir -p "$worktree/$(dirname "$f")"
      cp -p "$main_tree/$f" "$worktree/$f"
      case "$(basename "$f")" in
        .env|.env.*|*.env|*.env.*)
          if [ "$worktree" != "$main_tree" ]; then
            python3 "$(dirname "$0")/offset-env.py" "$(basename "$worktree")" "$worktree/$f"
          fi
          ;;
      esac
      echo "copied: $f"
    done

# Never a symlinked node_modules: it breaks tools that resolve their root.
git -C "$worktree" ls-files -- '*pnpm-lock.yaml' '*package-lock.json' | while read -r lock; do
  dir="$worktree/$(dirname "$lock")"
  case "$lock" in
    *pnpm-lock.yaml) (cd "$dir" && pnpm install --frozen-lockfile --prefer-offline --config.strict-dep-builds=false) ;;
    *package-lock.json) (cd "$dir" && npm ci --prefer-offline) ;;
  esac
done
bash "$(dirname "$0")/warm-caches.sh" "$worktree"
echo "worktree ready: $worktree"
