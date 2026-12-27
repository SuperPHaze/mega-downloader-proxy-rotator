#!/usr/bin/env bash
# Linux launcher.   run.sh = window,   run.sh --cli <link>... = terminal only.
# Works from the installed copy and from a checkout with its own venv/.
set -euo pipefail
cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"

[ -x venv/bin/python ] || { echo "Not installed yet: run ./install.sh first." >&2; exit 1; }

if [ -z "${MDPR_DOWNLOAD_DIR:-}" ]; then
    base="$(xdg-user-dir DOWNLOAD 2>/dev/null || true)"
    # xdg-user-dir answers $HOME when no download folder is configured.
    if [ -z "$base" ] || [ "${base%/}" = "${HOME%/}" ]; then base="$HOME/Downloads"; fi
    export MDPR_DOWNLOAD_DIR="$base/Mega"
fi

if [ "${1:-}" = "--cli" ]; then
    shift
    exec venv/bin/python -m tools.cli_download "$@"
fi
exec venv/bin/python -m src.main "$@"
