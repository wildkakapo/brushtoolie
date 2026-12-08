#!/bin/sh
# Start the Brushtoolie gallery at http://127.0.0.1:8642
cd "$(dirname "$0")"
( sleep 1; open "http://127.0.0.1:8642" ) &
exec python3 -m http.server 8642 --bind 127.0.0.1
