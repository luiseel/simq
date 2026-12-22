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

configure_path() {
  case ":${PATH:-}:" in
    *":$HOME/.local/bin:"*) return 0 ;;
  esac

  case "${SHELL:-}" in
    */zsh)
      # .zshenv, not .zshrc: zsh reads .zshrc only in interactive shells, so
      # `ssh host simq ...`, `zsh -lc` and scripts would not find simq.
      zdir="${ZDOTDIR:-$HOME}"
      rc_file="$zdir/.zshenv"
      for f in "$zdir/.zshenv" "$zdir/.zshrc"; do
        if [ -f "$f" ] && grep -Fxq "$path_entry" "$f"; then
          return 0
        fi
      done
      if [ "$path_mode" = ask ] && [ -t 0 ] && [ -t 2 ]; then
        printf 'Add ~/.local/bin to your PATH for future terminals? [Y/n] ' >&2
        if IFS= read -r answer; then
          case "$answer" in
            ''|[Yy]|[Yy][Ee][Ss]) path_mode=update ;;
          esac
        fi
      fi
      if [ "$path_mode" = update ] && printf '\n%s\n' "$path_entry" >> "$rc_file"; then
        printf 'Added ~/.local/bin to your PATH in %s for future terminals.\n' "$rc_file"
        return 0
      fi
      ;;
    *)
      if [ "$path_mode" = update ]; then
        echo 'Automatic PATH updates are only supported for zsh.' >&2
      fi
      ;;
  esac

  printf 'To enable simq by name, add this to your shell startup file:\n  %s\n' "$path_entry"
  [ "$path_mode" != update ]
}

exit_status=0
configure_path || exit_status=$?

# Print a command the user can paste into their current shell.
# shellcheck disable=SC2016
echo 'Next: "$HOME/.local/bin/simq" init'
exit "$exit_status"
