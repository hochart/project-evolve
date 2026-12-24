#!/usr/bin/env bash
# Installs an Evolve AI node on macOS or Linux, then starts it.
#   curl -fsSL https://raw.githubusercontent.com/hochart/project-evolve/main/install.sh | bash
# Set EVOLVE_DIR to choose another folder.
set -euo pipefail

main() {
  local repo="${EVOLVE_REPO:-https://github.com/hochart/project-evolve.git}"
  local dir="${EVOLVE_DIR:-$HOME/evolve-ai}"
  local py="" c

  say() { printf '\n%s\n' "$1"; }
  stop() { printf '\n%s\n' "$1" >&2; exit 1; }

  command -v git >/dev/null || stop "Git is needed first. On a Mac, run: xcode-select --install"
  for c in python3.13 python3.12 python3.11 python3.10 python3; do
    if command -v "$c" >/dev/null && "$c" -c 'import sys, venv; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then py="$c"; break; fi
  done
  [ -n "$py" ] || stop "Python 3.10 or newer is needed first. Get it from https://www.python.org/downloads/ and run this again."

  if [ -d "$dir/.git" ]; then
    say "Updating Evolve AI in $dir"
    git -C "$dir" pull --ff-only
  elif [ -e "$dir" ]; then
    stop "$dir already exists and isn't an Evolve AI install. Set EVOLVE_DIR to another folder."
  else
    say "Downloading Evolve AI to $dir"
    git clone --depth 1 "$repo" "$dir"
  fi

  say "Setting up its own Python environment"
  [ -x "$dir/.venv/bin/python" ] || "$py" -m venv "$dir/.venv"
  "$dir/.venv/bin/python" -m pip install --quiet --disable-pip-version-check -r "$dir/requirements.txt"

  if ! command -v ollama >/dev/null && [ ! -d /Applications/Ollama.app ]; then
    say "To run models on this computer, install Ollama from https://ollama.com/download. The app will guide you."
  fi

  if [ -n "${EVOLVE_NO_START:-}" ]; then say "Installed."; return; fi
  if [ "$(uname)" = Darwin ] || { command -v systemctl >/dev/null && systemctl --user show-environment >/dev/null 2>&1; }; then
    say "Starting Evolve in the background"
    exec "$dir/.venv/bin/python" "$dir/evolve_service.py" install </dev/null
  fi
  say "Starting your node at http://127.0.0.1:8765. Keep this window open. Press Ctrl+C to stop."
  printf 'To start it again later: %s\n' "$dir/.venv/bin/python $dir/node_server.py serve"
  (
    sleep 2
    if command -v open >/dev/null; then open http://127.0.0.1:8765
    elif command -v xdg-open >/dev/null; then xdg-open http://127.0.0.1:8765; fi
  ) >/dev/null 2>&1 &
  exec "$dir/.venv/bin/python" "$dir/node_server.py" serve </dev/null
}

main "$@"
