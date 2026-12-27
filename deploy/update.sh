#!/usr/bin/env bash
# Linux only. Run from a dedicated, trusted clone after the initial manual deployment.
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
: "${HISTUDY_TRUSTED_REMOTE:?Set HISTUDY_TRUSTED_REMOTE to the approved repository URL}"
export GIT_TERMINAL_PROMPT=0
exec 9>"$(git rev-parse --git-path hi-study-update.lock)"
flock -n 9 || exit 0

fail() { echo "hi-study: $*" >&2; exit 1; }
compose() { docker compose -p hi-study -f deploy/compose.yaml "$@"; }
healthy() {
    curl --noproxy '*' -fsS --max-time 3 http://127.0.0.1:8136/api/health |
        python3 -c 'import json, sys; r=json.load(sys.stdin); sys.exit(any(r.get(k) != "ok" for k in ("status", "database")))'
}
wait_healthy() {
    for attempt in {1..20}; do
        if healthy 2>/dev/null; then return 0; fi
        sleep 2
    done
    return 1
}
clean_main() {
    [[ "$(git branch --show-current)" == main ]] || fail "expected branch main"
    [[ "$(git remote get-url origin)" == "$HISTUDY_TRUSTED_REMOTE" ]] || fail "untrusted origin"
    local changes
    changes=$(git status --porcelain --untracked-files=normal)
    [[ -z "$changes" ]] || fail "working tree has local changes"
}
clean_main
old=$(git rev-parse HEAD)
git fetch --no-tags origin refs/heads/main
next=$(git rev-parse --verify 'FETCH_HEAD^{commit}')
[[ "$old" != "$next" ]] || exit 0
git merge-base --is-ancestor "$old" "$next" || fail "main diverged, refusing to rewrite history"
git diff --quiet "$old" "$next" -- deploy .dockerignore .env data || fail "review deployment changes manually"
[[ -f .env ]] || fail "configure .env first"
running=$(compose ps -q web)
[[ -n "$running" ]] && healthy || fail "deploy a healthy baseline first"
previous=$(docker inspect --format '{{.Image}}' "$running")

stage=$(mktemp -d)
swapped=0
finish() {
    local status=$?
    trap - EXIT
    if (( swapped )); then
        echo "hi-study: restoring the previous image" >&2
        if docker image tag "$previous" hi-study:current &&
           compose up -d --no-build --no-deps --force-recreate web && wait_healthy; then
            echo "hi-study: previous service restored" >&2
        else
            echo "hi-study: ROLLBACK FAILED, check container logs immediately" >&2
        fi
        status=1
    fi
    rm -rf -- "$stage"
    exit "$status"
}
trap finish EXIT
trap 'exit 130' INT TERM HUP

# The build context contains the candidate commit only. No live data or secrets in tests.
git archive "$next" -- todo tests requirements.txt requirements-dev.txt deploy/Dockerfile .dockerignore |
    tar -xf - -C "$stage"
docker build --target checks -t hi-study:checks -f "$stage/deploy/Dockerfile" "$stage"
docker run --rm --network none hi-study:checks
docker build --target runtime -t hi-study:candidate -f "$stage/deploy/Dockerfile" "$stage"

clean_main
[[ "$(git rev-parse HEAD)" == "$old" && "$(compose ps -q web)" == "$running" ]] || fail "baseline changed"
docker image tag "$previous" hi-study:previous
swapped=1
docker image tag hi-study:candidate hi-study:current
compose up -d --no-build --no-deps --force-recreate web
wait_healthy || fail "new service failed its HTTP health check"
clean_main
[[ "$(git rev-parse HEAD)" == "$old" ]] || fail "checkout changed"
git merge --ff-only --no-overwrite-ignore "$next"
swapped=0
echo "hi-study: deployed $next"
