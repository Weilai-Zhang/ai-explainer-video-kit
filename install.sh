#!/usr/bin/env bash
# Install every skill in this kit into Claude Code and/or Codex by symlinking skills/<name> into the agent's skills folder.
#
# usage:
#   ./install.sh                 # Claude Code (~/.claude/skills)
#   ./install.sh --codex         # Codex (~/.codex/skills)
#   ./install.sh --all           # both
#   ./install.sh --copy          # copy instead of symlink (add to any of the above)
#   ./install.sh --only finance-shorts-explainer,explainer-video-router
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
TARGETS=("$HOME/.claude/skills")
MODE=link
ONLY=""
while [ $# -gt 0 ]; do
  case "$1" in
    --codex) TARGETS=("$HOME/.codex/skills") ;;
    --all) TARGETS=("$HOME/.claude/skills" "$HOME/.codex/skills") ;;
    --copy) MODE=copy ;;
    --only) ONLY="$2"; shift ;;
    -h|--help) sed -n '2,9p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

for dir in "$HERE"/skills/*/; do
  name="$(basename "$dir")"
  if [ -n "$ONLY" ] && [[ ",$ONLY," != *",$name,"* ]]; then continue; fi
  for t in "${TARGETS[@]}"; do
    mkdir -p "$t"
    dest="$t/$name"
    if [ -e "$dest" ] || [ -L "$dest" ]; then
      echo "skip  $dest (already exists; remove it first to reinstall)"
      continue
    fi
    if [ "$MODE" = copy ]; then cp -R "$dir" "$dest"; else ln -s "${dir%/}" "$dest"; fi
    echo "added $dest"
  done
done

cat <<'EOF'

Done. Next steps:
  - Restart your agent so it picks up the new skills, then ask: "做一条讲解视频" / "make an explainer video".
  - Check prerequisites in README.md (Python 3, Node 22+, ffmpeg).
  - anything2explainer is PolyForm Noncommercial: commercial use needs the author's permission.
EOF
