#!/bin/bash
# usage: snapshot.sh <worktree> : makes the worktree's core/sail/lmdb equal to the real tree's working copy (tracked changes + untracked files).
W="$1"; R=/Users/havardottestad/Documents/Programming/rdf4j-small-things
cd "$W" && git checkout -q -- core/sail/lmdb && git clean -qfd core/sail/lmdb/src
cd "$R" && git diff HEAD -- core/sail/lmdb > "$W/.snapshot.patch"
cd "$W" && { test ! -s .snapshot.patch || git apply .snapshot.patch; }
cd "$R" && git ls-files --others --exclude-standard core/sail/lmdb/src | grep -v ZzScratch | while read f; do mkdir -p "$W/$(dirname "$f")"; cp "$f" "$W/$f"; done
cd "$W" && git status --short | wc -l
