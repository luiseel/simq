#!/bin/sh
set -e
here="$(cd "$(dirname "$0")" && pwd)"

mkdir -p "$HOME/.local/bin" "$HOME/.agents/skills" "$HOME/.claude/skills"
ln -sfn "$here/skills/simq/bin/simq" "$HOME/.local/bin/simq"
ln -sfn "$here/skills/simq" "$HOME/.agents/skills/simq"
ln -sfn ../../.agents/skills/simq "$HOME/.claude/skills/simq"

echo "Installed:"
echo "  $HOME/.local/bin/simq"
echo "  $HOME/.agents/skills/simq"
echo "  $HOME/.claude/skills/simq"
echo "Next: simq init"
