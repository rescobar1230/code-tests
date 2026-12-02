#!/usr/bin/env bash
# Passes iff /work/answer.txt is exactly "slow prompt" plus a newline.
set -u
if [ ! -f /work/answer.txt ]; then
  echo "answer.txt missing"
  exit 1
fi
actual="$(cat /work/answer.txt; printf x)"
if [ "${actual%x}" != "slow prompt"$'\n' ]; then
  echo "answer.txt mismatch"
  exit 1
fi
