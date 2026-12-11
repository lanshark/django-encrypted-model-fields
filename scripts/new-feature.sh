#!/usr/bin/env sh
# Scaffold a document-first feature folder and its agent skill symlinks.
# Managed by agent-copier-template; changes are overwritten by `copier update`.
#
# Usage: scripts/new-feature.sh <feature-slug>
set -eu

usage() {
    echo "Usage: $0 <feature-slug>   (kebab-case, e.g. user-onboarding)" >&2
    exit 1
}

[ $# -eq 1 ] || usage
name=$1

case $name in
    -* | *[!a-z0-9-]* | *--* | *- | "") usage ;;
esac

root=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
cd "$root"

[ -d features/_template ] || { echo "features/_template not found in $root" >&2; exit 1; }
[ ! -e "features/$name" ] || { echo "features/$name already exists" >&2; exit 1; }

cp -R features/_template "features/$name"
# Fill in the slug placeholder in the copied documents.
for f in "features/$name"/*.md; do
    sed "s/<feature-slug>/$name/g" "$f" >"$f.tmp" && mv "$f.tmp" "$f"
done

mkdir -p .agents/skills
ln -sfn "../../features/$name" ".agents/skills/$name"
mkdir -p .claude/skills
ln -sfn "../../features/$name" ".claude/skills/$name"

echo "Created features/$name with skill symlinks."
echo "Next: fill in features/$name/feature.md and record the prompt in history.md."
