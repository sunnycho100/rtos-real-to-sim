#!/bin/bash
# Laptop side of the Mac mini -> CHTC bridge. The laptop holds the Duo-authenticated CHTC connection; the mini
# cannot reach CHTC or ssh into the laptop, but the laptop can ssh into the mini. So mini agents queue requests in
# macmini:~/jobs/rtos/chtc_q/ and this loop runs them (harness/chtc.sh writes the requests):
#   <id>.cmd  a command to run on CHTC; its stdout and stderr stream back to <id>.out, exit code to <id>.rc
#   <id>.put  one line "SRC DST": copy macmini:~/jobs/rtos/SRC to chtc:DST (bytes stream through the laptop; keep small)
# Start on the laptop:  nohup bash harness/chtc_relay.sh > ~/Library/Logs/rtos_chtc_relay.log 2>&1 &
# Only runs commands on CHTC, never on the laptop.
Q=jobs/rtos/chtc_q
ssh -n macmini "mkdir -p ~/$Q"
while true; do
  for f in $(ssh -n macmini "ls ~/$Q" | grep -E '[.](cmd|put)$'); do
    id=${f%.*}
    ssh -n macmini "mv ~/$Q/$f ~/$Q/$id.run" || continue
    if [ "${f##*.}" = cmd ]; then
      cmd=$(ssh -n macmini "cat ~/$Q/$id.run")
      ssh -n -o BatchMode=yes chtc "$cmd" 2>&1 | ssh macmini "cat > ~/$Q/$id.out"
      rc=${PIPESTATUS[0]}
    else
      read -r src dst <<< "$(ssh -n macmini "cat ~/$Q/$id.run")"
      case "$src$dst" in *..*) echo "refused: path with .." | ssh macmini "cat > ~/$Q/$id.out"; rc=2;;
        *) ssh -n macmini "cat ~/jobs/rtos/$src" | ssh -o BatchMode=yes chtc "cat > $dst" 2>&1; rc=$?; echo "put $src -> $dst rc $rc" | ssh macmini "cat > ~/$Q/$id.out";; esac
    fi
    ssh -n macmini "echo $rc > ~/$Q/$id.rc; rm -f ~/$Q/$id.run"
    echo "$(date +%T) $id ${f##*.} rc $rc"
  done
  sleep 15
done
