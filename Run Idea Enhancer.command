#!/usr/bin/env bash

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_DIR" || exit 1

bash "$PROJECT_DIR/run_mac.sh"
STATUS=$?

if [ "$STATUS" -eq 130 ] || [ "$STATUS" -eq 143 ] || [ "$STATUS" -eq 2 ]; then
  printf '\nIdea Enhancer stopped.\n'
elif [ "$STATUS" -ne 0 ]; then
  printf '\nIdea Enhancer could not start. Review the message above.\n'
fi
printf '\nPress Return to close this window.\n'
read -r _
exit "$STATUS"
