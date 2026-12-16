#!/usr/bin/env bash
# On Windows run it in Git Bash. Pull every project's new commits into this repo (history kept), refresh flowmap and notes, commit.
set -eo pipefail
cd "$(dirname "$0")"
WS=..
for name in logparse async-batch-fetcher aiofetch stream-svc; do
    if ! git remote | grep -qx "$name"; then
        git remote add "$name" "$WS/projects/$name"
    fi
    git fetch -q "$name"
    if [ -d "projects/$name" ]; then
        git merge -q -X subtree="projects/$name/" "$name/main" -m "Sync projects/$name" || true
    else
        git merge -q -s ours --no-commit --allow-unrelated-histories "$name/main"
        git read-tree --prefix="projects/$name/" -u "$name/main"
        git commit -q -m "Add projects/$name with its history"
    fi
done
# the flowmap copy was flowmap/ before it split into flowmap_tests/ and flowmap_playground/: rename it once, history kept
if [ -d flowmap ] && [ ! -d flowmap_tests ]; then git mv flowmap flowmap_tests; fi
mkdir -p projects/interview-notes flowmap_tests flowmap_playground
# copy a folder with tar (Git Bash on Windows has no rsync): copy FROM TO [names to leave out]
copy() {
    from=$1 to=$2
    shift 2
    tar -C "$from" --exclude=.venv --exclude=__pycache__ --exclude=.git "${@/#/--exclude=}" -cf - . | tar -C "$to" -xf -
}
copy "$WS/interview-notes" projects/interview-notes .obsidian  # the real notes folder (w01 onward)
# a file deleted there goes here too; the design drafts stay, because a new clone of the workspace doesn't have them
git ls-files -z flowmap_tests flowmap_playground ':!flowmap_playground/design-concepts' | xargs -0 rm -f
copy "$WS/flowmap_tests" flowmap_tests exports
# the playground's code only: your runs and its built page stay on your machine
copy "$WS/flowmap_playground" flowmap_playground ./runs ./build
git add -A
git diff --cached --quiet || git commit -q -m "Sync flowmap and interview notes"
git log --oneline -1
