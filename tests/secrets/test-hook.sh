#!/bin/sh
# Proves that the commit hook blocks a key and lets ordinary changes through.
set -eu
hook="$(cd "$(dirname "$0")/../.." && pwd)/.githooks/pre-commit"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
cd "$work"
git init -q

echo "hello" > note.txt
git add note.txt
if ! sh "$hook" >/dev/null 2>&1; then
    echo "FAIL: an ordinary change was blocked"
    exit 1
fi

# Made up on each run, so this file never contains anything that looks like a key.
fake="ghp_$(head -c 400 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | cut -c1-36)"
echo "token = \"$fake\"" > settings.txt
git add settings.txt
if sh "$hook" > output.txt 2>&1; then
    echo "FAIL: a key was not blocked"
    exit 1
fi
if grep -q "$fake" output.txt; then
    echo "FAIL: the key was printed in full"
    exit 1
fi
grep -q "the secret check failed" output.txt
echo "PASS: ordinary changes go through and keys are blocked"
