#!/bin/sh
set -e

mkdir -p /app/data/uploads /app/data/cache /app/eval/results
chown -R huida:huida /app/data /app/eval/results

exec gosu huida "$@"
