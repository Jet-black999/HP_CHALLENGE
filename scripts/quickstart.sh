#!/usr/bin/env bash
set -euo pipefail

fail() {
  printf 'Quick start failed. %s\n' "$1" >&2
  exit 1
}

case "$#:${1:-}" in
  0:) compose=(docker compose) ;;
  1:--podman) compose=(podman compose) ;;
  *) fail 'Usage: bash scripts/quickstart.sh [--podman]' ;;
esac

command -v curl >/dev/null || fail 'Install curl and try again.'
"${compose[@]}" version >/dev/null || fail "Set up ${compose[*]} and try again."

published_port() {
  local binding port
  binding=$("${compose[@]}" port "$1" "$2") || return 1
  # Docker Compose prints host:port. Podman Compose can print just the port.
  port=${binding##*:}
  if [[ ! $port =~ ^[0-9]{1,5}$ ]]; then
    printf 'Could not identify the published port for %s.\n' "$1" >&2
    return 1
  fi
  printf '%s\n' "$port"
}

check_http() {
  curl --fail --silent --show-error --noproxy '*' --max-time 3 --output /dev/null "$1"
}

wait_for_http() {
  local url=$1 deadline=$((SECONDS + 120))
  until check_http "$url" 2>/dev/null; do
    if (( SECONDS >= deadline )); then
      fail "Timed out waiting for $url. Check the Compose service logs."
    fi
    sleep 2
  done
}

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." || fail 'Could not open the repository root.'
if [[ ! -e .env && ! -L .env ]]; then
  (set -o noclobber; cat .env.example > .env) || fail 'Could not create .env from .env.example.'
fi
mkdir -p .tools/ollama-models || fail 'Could not prepare the Ollama model directory.'

compose+=(-f compose.yaml -f compose.ollama.yaml)
printf 'Building and starting the services. The first run can take several minutes.\n'
"${compose[@]}" up --build -d || fail 'Could not build and start the Compose services.'

ollama_port=$(published_port ollama 11434) || fail 'Could not find the published Ollama port.'
frontend_port=$(published_port frontend 80) || fail 'Could not find the published frontend port.'
frontend_url="http://127.0.0.1:$frontend_port"

printf 'Waiting for Ollama.\n'
wait_for_http "http://127.0.0.1:$ollama_port/api/tags"

model=$("${compose[@]}" exec -T api python -c 'import os; print(os.environ["LLM_MODEL"])') \
  || fail 'Could not read the chat model configured in the API.'

if "${compose[@]}" exec -T ollama ollama show "$model" >/dev/null 2>&1; then
  printf 'Using the cached model %s.\n' "$model"
else
  printf 'Downloading %s.\n' "$model"
  "${compose[@]}" exec -T ollama ollama pull "$model" || fail 'Could not download the chat model.'
  "${compose[@]}" exec -T ollama ollama show "$model" >/dev/null || fail 'Could not verify the chat model in Ollama.'
fi

printf 'Checking the chat and Dashboard.\n'
wait_for_http "$frontend_url/ready"
check_http "$frontend_url/" || fail 'Could not reach the chat page.'
check_http "$frontend_url/api/v1/metrics/overview?hours=24" \
  || fail 'Could not reach the Dashboard metrics endpoint. For an existing install, see the rebuild steps in docs/DEVELOPMENT.md.'

printf '\nChat: %s/\nDashboard: %s/#dashboard\n' "$frontend_url" "$frontend_url"
printf 'To confirm inference, ask in the chat: “Quais GPUs existem na infraestrutura?”\n'
