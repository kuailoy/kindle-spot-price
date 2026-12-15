#!/bin/sh
# Start the "Update price image" GitHub workflow through the workflow_dispatch API.
#
#   ksp-dispatch true    main run: always render
#   ksp-dispatch false   check run: the workflow renders only if images are missing
#
# Run by systemd (ksp-dispatch@.service); output goes to the journal:
#   journalctl -u 'ksp-dispatch@*'
#
# Settings (environment, from /etc/kindle-spot-price/env):
#   KSP_REPO        owner/repo, e.g. kuailoy/kindle-spot-price
#   KSP_WORKFLOW    workflow file name (default update.yml)
#   KSP_REF         branch (default main)
# Token: $CREDENTIALS_DIRECTORY/token (systemd LoadCredential), or the file in
#   KSP_TOKEN_FILE. Never passed on the command line, so it does not show up in `ps`.

set -u

force=${1:-}
case "$force" in
    true|false) ;;
    *) echo "usage: $0 true|false" >&2; exit 2 ;;
esac

repo=${KSP_REPO:-}
[ -n "$repo" ] || { echo "KSP_REPO is not set (owner/repo)" >&2; exit 2; }
workflow=${KSP_WORKFLOW:-update.yml}
ref=${KSP_REF:-main}

token_file=${KSP_TOKEN_FILE:-${CREDENTIALS_DIRECTORY:-/nonexistent}/token}
token=$( { tr -d ' \r\n' < "$token_file"; } 2>/dev/null )
[ -n "$token" ] || { echo "no token in $token_file" >&2; exit 2; }

url="https://api.github.com/repos/$repo/actions/workflows/$workflow/dispatches"
body=$(printf '{"ref":"%s","inputs":{"force":"%s"}}' "$ref" "$force")
resp=$(mktemp) || exit 1
trap 'rm -f "$resp"' EXIT

# Retry network errors and GitHub 5xx (a duplicate dispatch is harmless);
# 4xx (bad token, wrong repo) will not fix itself, so stop.
attempt=1
while :; do
    code=$(printf 'Authorization: Bearer %s\n' "$token" | curl -sS --max-time 30 \
        -o "$resp" -w '%{http_code}' -X POST \
        -H @- \
        -H "Accept: application/vnd.github+json" \
        -H "X-GitHub-Api-Version: 2022-11-28" \
        -H "User-Agent: kindle-spot-price-timer" \
        -d "$body" "$url" 2>&1)
    code=$(printf '%s' "$code" | tail -c 3)
    case "$code" in
        204)
            echo "force=$force: workflow started (HTTP 204, attempt $attempt)"
            exit 0 ;;
        000|5??)
            if [ "$attempt" -lt 4 ]; then
                echo "force=$force: HTTP $code, retrying in 30 s (attempt $attempt)"
                attempt=$((attempt + 1)); sleep 30; continue
            fi ;;
    esac
    msg=$(head -c 300 "$resp" 2>/dev/null | tr '\n' ' ')
    hint=""
    [ "$code" = 401 ] && hint=" (token wrong or expired: replace /etc/kindle-spot-price/token)"
    [ "$code" = 403 ] && hint=" (token lacks Actions: Read and write on $repo)"
    [ "$code" = 404 ] && hint=" (check KSP_REPO / KSP_WORKFLOW, and that the token covers $repo)"
    echo "force=$force: FAILED, HTTP $code$hint: $msg" >&2
    exit 1
done
