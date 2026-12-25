#!/bin/sh
set -eu

backend_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
python="$backend_dir/../.venv/bin/python"

if [ ! -x "$python" ]; then
  echo "Project virtual environment missing. From the repository root, run:" >&2
  echo "  python3.13 -m venv .venv" >&2
  echo "  .venv/bin/python -m pip install -r backend/requirements.txt" >&2
  exit 1
fi

if ! "$python" -c 'import pwdlib, docx, faiss, google.genai' >/dev/null 2>&1; then
  echo "Backend dependencies missing from the project virtual environment. Run:" >&2
  echo "  .venv/bin/python -m pip install -r backend/requirements.txt" >&2
  exit 1
fi

cd "$backend_dir"
exec "$python" -m uvicorn app.main:app --reload "$@"
