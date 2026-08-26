#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────
#  Object Crusher — trending topic video prompt builder
#  Push this project to GitHub in one go.
#
#  BEFORE RUNNING:
#   1. Create an EMPTY repository on github.com (no README, no license)
#   2. If pushing over HTTPS with a Personal Access Token, the token
#      needs BOTH the `repo` and `workflow` scopes (workflow files inside).
# ─────────────────────────────────────────────────────────────
set -euo pipefail
cd "$(dirname "$0")"

read -rp "GitHub username or org: " GH_USER
read -rp "Repository name [Object-Crusher-Trending-Topic-Video-Prompt-Builder]: " GH_REPO
GH_REPO=${GH_REPO:-Object-Crusher-Trending-Topic-Video-Prompt-Builder}

echo
echo "Remote protocol:"
echo "  1) HTTPS (credential prompt)"
echo "  2) SSH"
read -rp "Choice [1]: " PROTO
PROTO=${PROTO:-1}
if [ "$PROTO" = "2" ]; then
  REMOTE="git@github.com:${GH_USER}/${GH_REPO}.git"
else
  REMOTE="https://github.com/${GH_USER}/${GH_REPO}.git"
fi

[ -d .git ] || git init
git add -A
git commit -m "Object Crusher — trending object → crusher video prompt builder" || true
git branch -M main
git remote remove origin 2>/dev/null || true
git remote add origin "$REMOTE"
git push -u origin main

SITE="https://${GH_USER}.github.io/${GH_REPO}/"
echo
echo "────────────────────────────────────────────────────────────"
echo "Pushed! ✅  Three quick finishing touches on GitHub:"
echo
echo "  1. Settings → Pages → Source: 'Deploy from a branch'"
echo "     → Branch: main /(root) → Save"
echo "  2. Repo main page → ⚙ About → paste into Description:"
echo "       🔴 Live site: ${SITE}"
echo "  3. Actions tab → enable workflows (trend feed refreshes every 6h)"
echo
echo "Live site (after Pages builds, ~1 min): ${SITE}"
echo "────────────────────────────────────────────────────────────"
