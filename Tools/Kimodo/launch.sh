#!/bin/bash
set -euo pipefail

package_dir=$(cd -- "$(dirname -- "$0")" && pwd -P)
request_path=$1
version_key=$(basename -- "$package_dir")
cache_dir=${XDG_CACHE_HOME:-"$HOME/.cache"}/ada-studio/kimodo
export UV_PROJECT_ENVIRONMENT="$cache_dir/environments/$version_key"
export UV_PYTHON_INSTALL_DIR="$cache_dir/python"
export HF_HOME=${HF_HOME:-"$HOME/.cache/huggingface"}
if ! /usr/lib/wsl/lib/nvidia-smi --query-gpu=name --format=csv,noheader >/dev/null 2>&1; then
    # Emit the same structured result as the worker before provisioning Python.
    job_id=$(basename -- "$(dirname -- "$request_path")")
    [[ "$job_id" =~ ^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$ ]] || exit 2
    printf '{"protocolVersion":2,"jobID":"%s","status":"cudaUnavailable"}\n' "$job_id"
    exit 3
fi
setsid "$package_dir/uv" run --project "$package_dir" --python 3.11 --locked --no-dev --no-build \
    python -B "$package_dir/worker.py" "$request_path" &
child=$!
stop_child() {
    trap '' HUP INT TERM
    kill -TERM -- "-$child" 2>/dev/null || true
    sleep 1
    kill -KILL -- "-$child" 2>/dev/null || true
    wait "$child" 2>/dev/null || true
    exit 130
}
trap stop_child HUP INT TERM
cancel_path=$(dirname -- "$request_path")/cancelled
while kill -0 "$child" 2>/dev/null; do
    if [[ -e "$cancel_path" ]]; then
        stop_child
    fi
    sleep 0.2
done
wait "$child"
