#!/usr/bin/env bash
set -euo pipefail

FORCE=0
TARGET="claude"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --force)
      FORCE=1
      shift
      ;;
    --target)
      [[ $# -ge 2 ]] || { echo "Missing value for --target (expected claude, agents, or all)." >&2; exit 1; }
      TARGET="$2"
      shift 2
      ;;
    --target=*)
      TARGET="${1#--target=}"
      shift
      ;;
    *)
      echo "Unknown option: $1" >&2
      echo "Usage: $0 [--target claude|agents|all] [--force]" >&2
      exit 1
      ;;
  esac
done

case "$TARGET" in
  claude) DEST_PARENTS=("$HOME/.claude/skills") ;;
  agents) DEST_PARENTS=("$HOME/.agents/skills") ;;
  all)    DEST_PARENTS=("$HOME/.claude/skills" "$HOME/.agents/skills") ;;
  *)
    echo "Invalid target: $TARGET (expected claude, agents, or all)." >&2
    exit 1
    ;;
esac

SOURCE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/.claude/skills/ai-documentary-studio"
[[ -f "$SOURCE/SKILL.md" ]] || { echo "Skill source not found: $SOURCE" >&2; exit 1; }

for DEST_PARENT in "${DEST_PARENTS[@]}"; do
  DEST="$DEST_PARENT/ai-documentary-studio"
  mkdir -p "$DEST_PARENT"
  if [[ -e "$DEST" ]]; then
    if [[ "$FORCE" -ne 1 ]]; then
      echo "Destination already exists: $DEST" >&2
      echo "Review it, then rerun with --force to replace it." >&2
      exit 1
    fi
    rm -rf -- "$DEST"
  fi
  cp -R "$SOURCE" "$DEST"
  echo "Installed ai-documentary-studio to $DEST"
done

echo "Open a new Claude Code, OpenCode, Codex, or Antigravity session and invoke /ai-documentary-studio or @ai-documentary-studio."
