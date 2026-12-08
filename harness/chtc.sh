#!/bin/sh
# Run a CHTC command from anywhere in the RTOS setup.
#   sh harness/chtc.sh 'condor_q -totals'          sh harness/chtc.sh 'cat ~/rtos-rnd/out/x.json' > x.json
#   sh harness/chtc.sh put SRC DST                 (on the mini: copy ~/jobs/rtos/SRC to chtc:DST; keep it small)
# On the laptop this is plain ssh chtc. On the Mac mini it goes through the laptop: directly when the laptop allows
# ssh in, otherwise through the queue that harness/chtc_relay.sh (running on the laptop) serves within ~15 s.
if [ "$(scutil --get LocalHostName 2>/dev/null)" = sunnysMACcas ]; then
  [ "$1" = put ] && exec scp -q "$HOME/jobs/rtos/$2" "chtc:$3"
  exec ssh chtc "$@"
fi
if [ "$1" != put ] && ssh -o BatchMode=yes -o ConnectTimeout=3 laptop true 2>/dev/null; then
  exec ssh laptop "ssh chtc $(printf '%q ' "$@")"
fi
Q=$HOME/jobs/rtos/chtc_q; mkdir -p "$Q"; id=$(date +%Y%m%d%H%M%S)-$$-$RANDOM
if [ "$1" = put ]; then printf '%s %s\n' "$2" "$3" > "$Q/$id.tmp" && mv "$Q/$id.tmp" "$Q/$id.put"
else printf '%s' "$*" > "$Q/$id.tmp" && mv "$Q/$id.tmp" "$Q/$id.cmd"; fi
n=0; while [ ! -f "$Q/$id.rc" ]; do sleep 3; n=$((n+3)); [ $n -ge 1200 ] && { echo "chtc relay: no answer in 20 min (is harness/chtc_relay.sh running on the laptop?)" >&2; exit 124; }; done
cat "$Q/$id.out"; rc=$(cat "$Q/$id.rc"); rm -f "$Q/$id.out" "$Q/$id.rc"; exit "$rc"
