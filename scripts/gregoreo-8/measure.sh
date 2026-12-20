#!/bin/sh
# Measures three checks on gregoreo commits, in gregoreo's dev container (Linux,
# the platform of the gates, ADR 0052), and writes scripts/gregoreo-8/growth.json.
#
#   sh scripts/gregoreo-8/measure.sh /path/to/gregoreo /path/to/gregoreo-worktree-with-compose
#
# Each commit's tree is piped in by `git archive` (with count.py added at its root),
# unpacked in the container's /tmp and counted there; nothing is mounted. The
# days are master's last first-parent commit of each day, 7 to 19 December, up
# to cdc2a52 (19 December, 09:21), the last master commit before the closure
# branch. The extra commits: the shard explorer's merge (eda6cfe) and its parent;
# on the closure branch, 8995559 (helpers folded, before any typing fix),
# 4190fd6 ("Types facts to the strict gate") and its parent; 43cfd79, the
# branch merged into master.
set -eu
REPO=$1
COMPOSE_DIR=$2
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$HERE/growth.json
TMP=$(mktemp)
for day in 07 08 09 10 11 12 13 14 15 16 17 18 19; do
    c=$(git -C "$REPO" rev-list -1 --first-parent --before="2026-12-$day 23:59:59" cdc2a52)
    echo "day $day $c"
done > "$TMP.list"
for extra in eda6cfe^1 eda6cfe 8995559 4190fd6^1 4190fd6 43cfd79; do
    echo "extra $extra $(git -C "$REPO" rev-parse "$extra")"
done >> "$TMP.list"
: > "$TMP"
while read -r kind label c; do
    git -C "$REPO" archive --prefix=t/ --add-file="$HERE/count.py" "$c" \
      | (cd "$COMPOSE_DIR" && perl -e 'alarm 900; exec @ARGV' \
           docker compose --profile dev run --rm -T dev \
           bash -c "mkdir -p /tmp/m && tar -xf - -C /tmp/m && cd /tmp/m/t && /opt/venv/bin/python count.py $c") \
      | grep "^{" | sed "s/^{/{\"kind\": \"$kind\", \"label\": \"$label\", /" >> "$TMP"
    tail -1 "$TMP" >&2
done < "$TMP.list"
python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; json.dump(rows, open(sys.argv[2], "w"), indent=2); open(sys.argv[2], "a").write("\n")' "$TMP" "$OUT"
rm -f "$TMP" "$TMP.list"
