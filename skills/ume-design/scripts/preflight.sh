#!/usr/bin/env bash
set -u

load_penpot_rc() {
  local rc_file="$1"
  [ -r "$rc_file" ] || return 0
  while IFS= read -r line; do
    local rest="${line#export }"
    local name="${rest%%=*}"
    local raw="${rest#*=}"
    if [[ ! "$name" =~ ^PENPOT_[A-Z0-9_]+$ ]]; then
      continue
    fi
    if [ -n "${!name+x}" ]; then
      continue
    fi
    if [[ "$raw" == \"*\" && "$raw" == *\" ]]; then
      raw="${raw:1:${#raw}-2}"
    elif [[ "$raw" == \'*\' && "$raw" == *\' ]]; then
      raw="${raw:1:${#raw}-2}"
    fi
    raw="${raw//\$\{HOME\}/$HOME}"
    raw="${raw//\$HOME/$HOME}"
    raw="${raw/#\~/$HOME}"
    export "$name=$raw"
  done < <(grep -E '^export PENPOT_[A-Z0-9_]+=' "$rc_file" 2>/dev/null || true)
}

expand_penpot_refs() {
  local target ref value
  for target in PENPOT_URL PENPOT_FLYT_FILE PENPOT_AGENT_ENV PENPOT_MCP_URL PENPOT_MCP_CONFIG PENPOT_FILE_TITLE; do
    value="${!target:-}"
    [ -n "$value" ] || continue
    for ref in PENPOT_URL PENPOT_FLYT_FILE PENPOT_AGENT_ENV PENPOT_MCP_URL PENPOT_MCP_CONFIG PENPOT_FILE_TITLE; do
      [ "$ref" != "$target" ] || continue
      [ -n "${!ref:-}" ] || continue
      value="${value//\$\{$ref\}/${!ref}}"
      value="${value//\$$ref/${!ref}}"
    done
    export "$target=$value"
  done
}

load_penpot_rc "$HOME/.bashrc"
load_penpot_rc "$HOME/.zshrc"
expand_penpot_refs

for name in PENPOT_URL PENPOT_FLYT_FILE PENPOT_AGENT_ENV; do
  if [ -z "${!name:-}" ]; then
    echo "$name must be set in the environment or shell rc" >&2
    exit 1
  fi
done

cd "$(dirname "$0")" || exit 1
STATE="${XDG_STATE_HOME:-$HOME/.local/state}/penpot-bot"
mkdir -p "$STATE"

node probe.mjs
probe_status=$?
if [ "$probe_status" -eq 0 ]; then
  exit 0
fi
if [ "$probe_status" -eq 2 ]; then
  echo "penpot MCP config error; fix config before restarting bot browser" >&2
  exit 2
fi

echo "restarting bot browser"
if [ -f "$STATE/keepalive.pid" ]; then
  old_pid="$(cat "$STATE/keepalive.pid" 2>/dev/null || true)"
  if [[ "$old_pid" =~ ^[0-9]+$ ]] && ps -p "$old_pid" -o args= 2>/dev/null | grep -q 'keepalive\.mjs'; then
    kill -- "-$old_pid" 2>/dev/null || kill "$old_pid" 2>/dev/null || true
  fi
fi
sleep 2
umask 077
nohup setsid node keepalive.mjs >> "$STATE/keepalive.log" 2>&1 &
bot_pid=$!
echo "$bot_pid" > "$STATE/keepalive.pid"

for _ in $(seq 12); do
  sleep 10
  if ! kill -0 "$bot_pid" 2>/dev/null; then
    echo "keepalive.mjs exited early; check $STATE/keepalive.log" >&2
    exit 1
  fi
  node probe.mjs && exit 0
done

echo "penpot still down; check PENPOT_URL and $STATE/keepalive.log" >&2
exit 1
