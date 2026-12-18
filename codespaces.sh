#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
LOG_DIR="$PWD/output/codespaces"
mkdir -p "$LOG_DIR"
setup() {
  python3 -m venv .venv
  .venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt
  npm ci
  .venv/bin/python tools/index_corpus.py
  # DPT uses Chromium in headless mode. PDF RAG does not require a browser driver.
  if [[ "${CODESPACES:-}" == true ]] && ! (command -v chromium >/dev/null && command -v chromedriver >/dev/null); then
    # Limit APT to the Debian image's signed package sources when available.
    # Unrelated third-party sources (e.g. Yarn) can have stale signing keys.
    # Never disable signature verification or modify the system sources.
    local apt_options=()
    if [[ -f /etc/apt/sources.list.d/debian.sources ]]; then
      apt_options=(-o Dir::Etc::sourcelist=/etc/apt/sources.list.d/debian.sources -o Dir::Etc::sourceparts=-)
    fi
    if ! (sudo apt-get "${apt_options[@]}" update && sudo apt-get "${apt_options[@]}" install -y --no-install-recommends chromium chromium-driver); then
      echo 'WARNING: Chromium setup failed; PDF demo remains available. Live DPT needs a compatible browser/driver.' >&2
    fi
  fi
}
wait_for() {
  local url="$1" i
  for i in {1..45}; do
    if curl --max-time 2 -fsS "$url" >/dev/null 2>&1; then return 0; fi
    sleep 1
  done
  return 1
}
start() {
  test -x .venv/bin/python && test -f node_modules/vite/bin/vite.js || { echo 'Run bash codespaces.sh setup first.' >&2; return 1; }
  export DPT_HEADLESS=1
  if command -v chromium >/dev/null; then export DPT_CHROME_BINARY="$(command -v chromium)"; fi
  if command -v chromedriver >/dev/null; then export DPT_CHROMEDRIVER="$(command -v chromedriver)"; fi
  if ! curl --max-time 2 -fsS http://127.0.0.1:5000/api/v1/legal/health >/dev/null 2>&1; then
    nohup .venv/bin/python selenium_dpt_server.py > "$LOG_DIR/flask.log" 2>&1 < /dev/null &
    echo "$!" > "$LOG_DIR/flask.pid"
  fi
  wait_for http://127.0.0.1:5000/api/v1/legal/health || { echo "Backend startup failed; see $LOG_DIR/flask.log" >&2; return 1; }
  if ! curl --max-time 2 -fsS http://127.0.0.1:5173/api/v1/legal/health >/dev/null 2>&1; then
    nohup node node_modules/vite/bin/vite.js --host "${CODESPACES_VITE_HOST:-0.0.0.0}" --port 5173 --strictPort > "$LOG_DIR/vite.log" 2>&1 < /dev/null &
    echo "$!" > "$LOG_DIR/vite.pid"
  fi
  wait_for http://127.0.0.1:5173/api/v1/legal/health || { echo "Frontend/proxy startup failed; see $LOG_DIR/vite.log" >&2; return 1; }
  if [[ -n "${CODESPACE_NAME:-}" && -n "${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN:-}" ]]; then
    echo "Open private forwarded port 5173 in the Ports tab: https://${CODESPACE_NAME}-5173.${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN}"
  else
    echo 'Measure Land ready at http://127.0.0.1:5173/'
  fi
}
case "${1:-}" in
  setup) setup ;;
  start) start ;;
  *) echo 'Usage: bash codespaces.sh setup | start' >&2; exit 2 ;;
esac
