#!/bin/bash
cd "$(dirname "$0")/backend" || exit

if [ -f .monitor.pid ]; then
    kill $(cat .monitor.pid)
    rm .monitor.pid
    echo "Stopped Monitor Engine"
fi

if [ -f .server.pid ]; then
    kill $(cat .server.pid)
    rm .server.pid
    echo "Stopped Web Server"
fi

echo "System stopped."
