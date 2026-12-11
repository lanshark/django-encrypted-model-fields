#!/usr/bin/env sh
# Point an existing AGENTS.md / CLAUDE.md at docs/ai/workflow.md.
# Safe to re-run: each line is added only if it is missing.
# Managed by agent-copier-template; changes are overwritten by `copier update`.
set -eu

root=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
cd "$root"

append_once() {
    # $1 = file, $2 = marker to search for, $3 = text to append
    if grep -qF "$2" "$1" 2>/dev/null; then
        echo "$1: already references $2"
    else
        printf '\n%s\n' "$3" >>"$1"
        echo "$1: added reference to $2"
    fi
}

append_once AGENTS.md "docs/ai/workflow.md" "## AI Development Workflow

Before changing code or shipped behavior, read and follow \`docs/ai/workflow.md\`.
It defines the working principles, the document-first workflow, the source-of-truth
order, and when to ask. Also follow the style rules in
\`docs/ai/standards/python.md\`."
# Checked separately so an AGENTS.md that already points at the workflow (for
# example after switching to language=python) still gets the Python guide.
append_once AGENTS.md "docs/ai/standards/python.md" "Also follow the style rules in \`docs/ai/standards/python.md\`."

append_once CLAUDE.md "@AGENTS.md" "@AGENTS.md"
append_once CLAUDE.md "@docs/ai/workflow.md" "@docs/ai/workflow.md"
append_once CLAUDE.md "@docs/ai/standards/python.md" "@docs/ai/standards/python.md"
