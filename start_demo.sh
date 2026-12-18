#!/bin/sh
# The whole channel with captions and no voices. Needs only Python. Costs nothing.
cd "$(dirname "$0")" && SHOW_DEMO=1 SHOW_SILENT=1 python3 -m show.server
