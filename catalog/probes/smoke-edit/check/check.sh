#!/usr/bin/env bash
# Passes iff /work/greeting.txt is exactly "goodbye world" plus a newline.
set -u
if [ ! -f /work/greeting.txt ]; then
  echo "greeting.txt missing"
  exit 1
fi
actual="$(cat /work/greeting.txt; printf x)"
if [ "${actual%x}" != "goodbye world"$'\n' ]; then
  echo "greeting.txt mismatch"
  exit 1
fi
