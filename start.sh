#!/bin/sh
# Start JARVIS Lite on macOS or Linux.
cd "$(dirname "$0")" && exec python3 jarvis.py "$@"
