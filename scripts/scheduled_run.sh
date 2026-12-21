#!/usr/bin/env bash
# Entry point for the Claude scheduled task (fresh cloud session each morning).
#   1. check out the radar branch (the register lives in git: data/radar.sqlite)
#   2. daily search, then one catch-up for authorities that failed
#   3. Monday/Thursday: wait until 07:00 Europe/London, then build the report
#   4. commit and push the register, reports and error log back to the branch
set -uo pipefail
BRANCH="${RADAR_BRANCH:-claude/lucid-tesla-xwiykl}"
cd "$(dirname "$0")/.."

git fetch -q origin "$BRANCH" && git checkout -q -B "$BRANCH" "origin/$BRANCH" || { echo "FATAL: cannot check out $BRANCH"; exit 1; }
python3 -m pip install -q -r requirements.txt

echo "=== Daily search $(TZ=Europe/London date '+%a %d %b %Y %H:%M %Z') ==="
python3 -m radar daily || echo "WARNING: daily search exited non-zero (see logs/errors.log)"
echo "=== Catch-up ==="
python3 -m radar catchup || echo "WARNING: catch-up exited non-zero"

DOW=$(TZ=Europe/London date +%u)   # 1=Mon 4=Thu
if [ "$DOW" = "1" ] || [ "$DOW" = "4" ]; then
  now=$(date +%s); target=$(TZ=Europe/London date -d "07:00" +%s)
  if [ "$now" -lt "$target" ]; then echo "Waiting until 07:00 London for report"; sleep $((target - now)); fi
  echo "=== Monday/Thursday report ==="
  python3 -m radar report || echo "WARNING: report generation failed"
fi

python3 -m radar status
git add data/radar.sqlite data/planit_areas.json data/press_notice_cache.json data/portal_health.json reports logs/errors.log 2>/dev/null
if ! git diff --cached --quiet; then
  git -c user.name="planning-radar" -c user.email="planning-radar@users.noreply.github.com" \
      commit -qm "Radar run $(TZ=Europe/London date '+%Y-%m-%d %H:%M %Z')"
  for i in 1 2 3 4; do
    git push -q origin "$BRANCH" && break
    echo "push failed (attempt $i), retrying"; sleep $((2**i))
    git fetch -q origin "$BRANCH" && git merge -q --no-edit -X ours "origin/$BRANCH" || true
  done
fi
echo "=== New alerts today ==="
grep -A8 "^## $(TZ=Europe/London date +%Y-%m-%d)" reports/alerts.md 2>/dev/null || echo "none"
