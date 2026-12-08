#!/bin/sh
# Run a CHTC command from the Mac mini through the laptop's authenticated CHTC connection (Duo once per 8 h there).
#   sh harness/chtc.sh 'condor_q -totals'        sh harness/chtc.sh 'cat ~/rtos-rnd/out/x.json' > x.json
# Keep transfers small: big outputs stay on CHTC or go to $RTOS_ARTIFACTS from the laptop. On the laptop itself this is plain ssh chtc.
[ "$(scutil --get LocalHostName 2>/dev/null)" = sunnysMACcas ] && exec ssh chtc "$@"
exec ssh laptop "ssh chtc $(printf '%q ' "$@")"
