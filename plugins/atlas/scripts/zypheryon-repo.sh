#!/usr/bin/env bash
# zypheryon-repo.sh - read-only inspection and safe staging helpers for pushing a generated package to a client repo.
# It never commits, pushes or opens a PR; the publish-github skill does that after the user confirms.
#
#   zypheryon-repo.sh inspect <repo>                          facts about a local clone
#   zypheryon-repo.sh plan    <repo> <sdf-dir> <package-dir>  list NEW and CHANGED files without touching anything
#   zypheryon-repo.sh stage   <repo> <branch> <sdf-dir> <package-dir>
#                                                         create <branch> from the default branch and copy files in
# <sdf-dir> is the folder inside the repo that holds suitecloud.config.js and src/ (relative to the repo root,
# or "." ). <package-dir> is the unzipped package folder containing sdf-project/ and solution-readme/.
# Copied: src/FileCabinet and src/Objects only. Never copied: project.json, the Word document, and manifest.xml or
# deploy.xml when the repo already has them (differences are reported instead).
set -euo pipefail
cmd="${1:-}"; repo="${2:-}"
die() { echo "ERROR: $*" >&2; exit 2; }
[ -n "$cmd" ] && [ -n "$repo" ] || die "usage: zypheryon-repo.sh inspect|plan|stage <repo> ..."
[ -d "$repo/.git" ] || die "not a git clone: $repo"
repo="$(cd "$repo" && pwd)"

default_branch() {
  local b
  b="$(git -C "$repo" symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null | sed 's#^origin/##')" || true
  if [ -z "$b" ]; then
    for c in main master; do git -C "$repo" show-ref --verify --quiet "refs/remotes/origin/$c" && { b="$c"; break; }; done
  fi
  echo "${b:-main}"
}

files_to_copy() {   # lists relative paths under sdf-project/src to copy
  (cd "$1/sdf-project/src" && find FileCabinet Objects -type f 2>/dev/null | LC_ALL=C sort)
}

case "$cmd" in
  inspect)
    echo "repo=$repo"
    echo "branch=$(git -C "$repo" rev-parse --abbrev-ref HEAD)"
    echo "default_branch=$(default_branch)"
    echo "remote=$(git -C "$repo" remote get-url origin 2>/dev/null || echo none)"
    if [ -z "$(git -C "$repo" status --porcelain)" ]; then echo "tree=clean"; else echo "tree=dirty"; fi
    if command -v gh >/dev/null 2>&1; then
      if gh auth status >/dev/null 2>&1; then echo "gh=authenticated"; else echo "gh=not-authenticated"; fi
    else echo "gh=missing"; fi
    echo "sdf_projects:"
    (cd "$repo" && find . -maxdepth 3 -name suitecloud.config.js -not -path '*/node_modules/*' | sed 's#/suitecloud.config.js$##; s#^\./##' | sed 's#^$#.#' | sort) | sed 's/^/  /'
    ;;
  plan|stage)
    if [ "$cmd" = plan ]; then sdf="${3:-}"; pkg="${4:-}"; else branch="${3:-}"; sdf="${4:-}"; pkg="${5:-}"; fi
    [ -n "$sdf" ] && [ -n "$pkg" ] || die "missing arguments"
    [ -d "$pkg/sdf-project/src" ] || die "package folder has no sdf-project/src: $pkg"
    [ -f "$repo/$sdf/suitecloud.config.js" ] || die "no suitecloud.config.js in $repo/$sdf"
    dest="$repo/$sdf/src"
    if [ "$cmd" = stage ]; then
      [ -n "$branch" ] || die "missing branch name"
      [[ "$branch" =~ ^(feature|hotfix)/ZY-[0-9]{4}(-[a-z0-9-]+)?$ || "$branch" =~ ^bugfix/[a-z0-9][a-z0-9-]*$ ]] \
        || die "branch '$branch' does not follow decision 12: feature/ZY-####, hotfix/ZY-#### or bugfix/<short-desc>"
      [ -z "$(git -C "$repo" status --porcelain)" ] || die "the working tree has uncommitted changes; clean it first"
      db="$(default_branch)"
      git -C "$repo" fetch -q origin
      git -C "$repo" show-ref --verify --quiet "refs/heads/$branch" && die "branch already exists locally: $branch"
      git -C "$repo" checkout -q -b "$branch" "origin/$db"
      echo "created $branch from origin/$db"
    fi
    new=0; changed=0; same=0
    while IFS= read -r f; do
      if [ ! -e "$dest/$f" ]; then echo "NEW      $sdf/src/$f"; new=$((new+1))
      elif cmp -s "$pkg/sdf-project/src/$f" "$dest/$f"; then same=$((same+1))
      else echo "CHANGED  $sdf/src/$f"; changed=$((changed+1)); fi
      if [ "$cmd" = stage ]; then mkdir -p "$(dirname "$dest/$f")"; cp "$pkg/sdf-project/src/$f" "$dest/$f"; fi
    done < <(files_to_copy "$pkg")
    # Solution READMEs travel beside the SDF project in the package (solution-readme/<Feature>/README.md), never inside it.
    # They are copied into the repo solution folder when none exists; an existing README is never overwritten.
    shopt -s nullglob
    readmes=0
    for rd in "$pkg"/solution-readme/*/; do
      [ -f "${rd}README.md" ] || continue
      feat="$(basename "$rd")"; rrel="FileCabinet/SuiteScripts/Zypheryon/$feat/README.md"
      if [ ! -e "$dest/$rrel" ]; then
        echo "NEW      $sdf/src/$rrel (README: committed to GitHub, never deployed)"; readmes=$((readmes+1))
        if [ "$cmd" = stage ]; then mkdir -p "$(dirname "$dest/$rrel")"; cp "${rd}README.md" "$dest/$rrel"; fi
      elif ! cmp -s "${rd}README.md" "$dest/$rrel"; then
        echo "NOTE     $sdf/src/$rrel already exists; not overwritten. Refresh it with the readme skill before the pre-PR gate."
      fi
    done
    shopt -u nullglob
    for m in manifest.xml deploy.xml; do
      if [ -f "$dest/$m" ]; then
        cmp -s "$pkg/sdf-project/src/$m" "$dest/$m" || echo "NOTE     $m already exists and differs; not copied. Merge features or paths by hand."
      else
        echo "NOTE     $m is missing in the repo project; not copied."
      fi
    done
    echo "SUMMARY new=$new changed=$changed identical=$same readmes=$readmes"
    ;;
  *) die "unknown command: $cmd" ;;
esac
