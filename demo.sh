#!/usr/bin/env bash
# One-command demo for the crash-resilient cofounder agent.
#
#   ./demo.sh setup     create .venv and install deps (once)
#   ./demo.sh run       start the agent under a supervisor that auto-restarts it when it dies
#   ./demo.sh kill      (in a 2nd terminal) kill -9 the agent mid-run; the supervisor restarts it
#   ./demo.sh crashtest run + automatic kill after N seconds (default 15) + auto-restart. Hands-free demo.
#   ./demo.sh status    workflow progress + graph counts + proof of no repeated work
#   ./demo.sh reset     wipe workflow state + graph to start a fresh search
#   ./demo.sh ui        live dashboard at http://localhost:8765 (read-only; run in its own tab)
#   ./demo.sh preflight check everything the demo needs, without changing anything
set -euo pipefail
cd "$(dirname "$0")"
APP_ID=cofounder-agent
PY=.venv/bin/python
mkdir -p data
# gRPC to local Dapr services must never go through an HTTP proxy.
export NO_PROXY="${NO_PROXY:+$NO_PROXY,}localhost,127.0.0.1" no_proxy="${no_proxy:+$no_proxy,}localhost,127.0.0.1"

ensure_dapr_services() {
  # Workflows need Dapr's placement + scheduler services. `dapr init` (Docker) runs them for you.
  # With `dapr init --slim` they are plain binaries, so start them here if nothing is listening.
  if ! (nc -z localhost 50005 2>/dev/null); then
    if [ -x "$HOME/.dapr/bin/placement" ]; then
      echo "starting dapr placement (slim mode)"; nohup "$HOME/.dapr/bin/placement" --healthz-port 58080 --metrics-port 59090 > data/placement.log 2>&1 &
    fi
  fi
  if ! (nc -z localhost 50006 2>/dev/null); then
    if [ -x "$HOME/.dapr/bin/scheduler" ]; then
      echo "starting dapr scheduler (slim mode)"; nohup "$HOME/.dapr/bin/scheduler" --port 50006 --override-broadcast-host-port localhost:50006 --healthz-port 58081 --metrics-port 59091 \
        --etcd-data-dir data/scheduler-etcd > data/scheduler.log 2>&1 &
    fi
  fi
  sleep 2
}

# Catalyst mode: if .env sets DAPR_GRPC_ENDPOINT, the app talks straight to Diagrid Catalyst
# (hosted Dapr: workflow engine + state). No local sidecar, placement or scheduler.
catalyst() { [ -f .env ] && grep -qE "^DAPR_GRPC_ENDPOINT=.+" .env; }

run_once() {
  if catalyst; then "$PY" -u -m agent.main; return; fi
  dapr run --app-id "$APP_ID" --resources-path ./resources --config ./dapr-config.yaml --dapr-grpc-port 50001 --dapr-http-port 3500 \
    --log-level warn -- "$PY" -u -m agent.main
}

supervise() {
  rm -f data/DONE
  if catalyst; then echo "mode: Diagrid Catalyst (see runs at https://catalyst.diagrid.io/workflows/executions)"; else echo "mode: local Dapr"; ensure_dapr_services; fi
  local n=1
  while true; do
    echo; echo "################ supervisor: launch #$n ################"
    local started=$SECONDS
    run_once || true
    if [ -f data/DONE ]; then echo "supervisor: workflow finished, exiting."; break; fi
    if [ $((SECONDS - started)) -lt 5 ] && [ "$n" -ge 3 ]; then
      echo "supervisor: agent keeps dying at startup, giving up. Check the error above."; exit 1
    fi
    echo; echo "💥 supervisor: agent died. Auto-restarting in 2s..."; sleep 2; n=$((n+1))
  done
}

kill_agent() {
  echo "💥 kill -9 agent + sidecar (simulated crash)"
  pkill -9 -f -- "-m agent\.main" || true
  pkill -9 -f "daprd.*$APP_ID" || true
}

status() {
  curl -s "localhost:3500/v1.0/workflows/dapr/minime-cofounder-search" 2>/dev/null | "$PY" -m json.tool 2>/dev/null \
    || echo "(agent not running; workflow state is safe in data/dapr_state.db)"
  "$PY" -m agent.report
}

case "${1:-}" in
  setup)
    PYBIN=""; for v in python3.13 python3.12 python3.11; do command -v $v >/dev/null && PYBIN=$v && break; done
    [ -n "$PYBIN" ] || { echo "Need Python 3.11-3.13 (brew install python@3.13)"; exit 1; }
    "$PYBIN" -m venv .venv && .venv/bin/pip install -q --upgrade pip && .venv/bin/pip install -q -r requirements.txt
    [ -f .env ] || cp .env.example .env
    echo "done. Next: dapr init (once), then ./demo.sh run" ;;
  run)       supervise ;;
  kill)      kill_agent ;;
  crashtest)
    secs="${2:-15}"
    (sleep "$secs"; echo; kill_agent) &
    supervise
    "$PY" -m agent.report ;;
  status)    status ;;
  ui)
    (sleep 1; command -v open >/dev/null && open http://localhost:8765) &
    "$PY" -m agent.ui ;;
  preflight)
    ok(){ printf "  %-34s %s\n" "$1" "$2"; }
    echo "preflight:"
    command -v dapr >/dev/null && ok "dapr CLI" "yes ($(dapr --version 2>/dev/null | head -1))" || ok "dapr CLI" "MISSING: brew install dapr/tap/dapr-cli"
    [ -x "$HOME/.dapr/bin/daprd" ] && ok "dapr runtime (dapr init)" "yes" || ok "dapr runtime (dapr init)" "MISSING: dapr init --slim"
    [ -x "$PY" ] && "$PY" -c "import dapr.ext.workflow, crewai, relate" 2>/dev/null && ok "python deps (.venv)" "yes" || ok "python deps (.venv)" "MISSING: ./demo.sh setup"
    [ -f .env ] && grep -qE "^(ANTHROPIC|OPENAI)_API_KEY=.+" .env && ok "LLM key in .env" "yes" || ok "LLM key in .env" "no (mock scoring)"
    ep=$(grep -E "^NASIKO_OTLP_ENDPOINT=" .env 2>/dev/null | cut -d= -f2- || true)
    if [ -n "$ep" ]; then curl -s -o /dev/null -m 2 "$ep" && ok "Nasiko collector ($ep)" "reachable" || ok "Nasiko collector ($ep)" "NOT reachable: start Docker + nasiko"; else ok "Nasiko tracing" "off (NASIKO_OTLP_ENDPOINT empty)"; fi
    catalyst && ok "durable backend" "Diagrid Catalyst" || ok "durable backend" "local Dapr (sqlite)"
    docker info >/dev/null 2>&1 && ok "Docker" "running" || ok "Docker" "not running (only needed for Nasiko)"
    for p in 3500 50001; do nc -z localhost $p 2>/dev/null && ok "port $p" "BUSY: ./demo.sh reset" || ok "port $p" "free"; done
    ;;
  reset)
    kill_agent >/dev/null 2>&1 || true
    if catalyst; then "$PY" -m agent.admin || true; fi
    pkill -f "scheduler.*data/scheduler-etcd" || true   # slim-mode services we started
    pkill -f "placement --healthz-port 58080" || true
    sleep 1
    rm -rf data/dapr_state.db* data/graph.rl* data/scheduler-etcd data/run_id data/run_log.jsonl data/DONE
    echo "state wiped" ;;
  *) sed -n '2,10p' "$0" ;;
esac
