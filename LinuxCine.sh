#!/usr/bin/env bash
cd ~/linuxplay
if [ -x venv/bin/python3 ]; then
    exec venv/bin/python3 linuxcine.py "$@"
fi
exec python3 linuxcine.py "$@"
