#!/bin/sh
set -e

usage() {
  echo "Usage: $0 [--update-path | --skip-path]"
}

path_mode=ask
case "$#:${1-}" in
  0:) ;;
  1:--update-path) path_mode=update ;;
  1:--skip-path) path_mode=skip ;;
  1:--help) usage; exit 0 ;;
  *) usage >&2; exit 2 ;;
esac

here="$(cd "$(dirname "$0")" && pwd)"

mkdir -p "$HOME/.local/bin" "$HOME/.agents/skills" "$HOME/.claude/skills"
ln -sfn "$here/skills/simq/bin/simq" "$HOME/.local/bin/simq"
ln -sfn "$here/skills/simq" "$HOME/.agents/skills/simq"
ln -sfn ../../.agents/skills/simq "$HOME/.claude/skills/simq"

echo "Installed:"
echo "  $HOME/.local/bin/simq"
echo "  $HOME/.agents/skills/simq"
echo "  $HOME/.claude/skills/simq"
# Expand these variables when zsh loads the startup file, not during install.
# shellcheck disable=SC2016
path_entry='export PATH="$HOME/.local/bin:$PATH"'
case ":${PATH:-}:" in
  *":$HOME/.local/bin:"*) ;;
  *)
    path_added=no
    case "${SHELL:-}" in
      */zsh)
        rc_file="${ZDOTDIR:-$HOME}/.zshrc"
        if [ -f "$rc_file" ] && grep -Fxq "$path_entry" "$rc_file"; then
          path_added=yes
        else
          if [ "$path_mode" = ask ] && [ -t 0 ] && [ -t 2 ]; then
            printf 'Add ~/.local/bin to your PATH in %s for future terminals? [Y/n] ' "$rc_file" >&2
            if IFS= read -r answer; then
              case "$answer" in
                ''|[Yy]|[Yy][Ee][Ss]) path_mode=update ;;
              esac
            fi
          fi
          if [ "$path_mode" = update ] && printf '\n%s\n' "$path_entry" >> "$rc_file"; then
            printf 'Added ~/.local/bin to your PATH in %s for future terminals.\n' "$rc_file"
            path_added=yes
          fi
        fi
        ;;
    esac
    if [ "$path_added" = no ]; then
      printf 'To enable simq by name, add this to your shell startup file:\n  %s\n' "$path_entry"
    fi
    ;;
esac

# Print a command the user can paste into their current shell.
# shellcheck disable=SC2016
echo 'Next: "$HOME/.local/bin/simq" init'
