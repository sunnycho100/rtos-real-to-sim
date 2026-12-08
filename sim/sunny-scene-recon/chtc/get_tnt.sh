#!/usr/bin/env bash
# Tanks and Temples training data, IDs from https://www.tanksandtemples.org/download/ (checked 2026-12-08).
# confirm=t skips Drive's virus-scan page; old 0B... IDs need their resourcekey.
set -euo pipefail
gd() { curl -fL -C - -o "$2" "https://drive.usercontent.google.com/download?id=$1&export=download&confirm=t"; }
# All GT eval files for 7 scenes (GT ply, COLMAP ply, SfM log, trans, json, mapping), 6.25 GB:
gd 1jAr3IDvhVmmYeDWi0D_JfgiHcl70rzVE trainingdata.zip
# Image sets (1 fps frames), per scene:
gd "0B-ePgl6HF260cV9lNmlZZGp6aUU&resourcekey=0-AvrSVlLY3Q6HP3oVVzSvsw" Meetingroom.zip   # 416 MB
gd "0B-ePgl6HF260NzQySklGdXZyQzA&resourcekey=0-luQ7Jaym5BQL6IjxsgXY9A" Barn.zip          # 503 MB
gd "0B-ePgl6HF260SmhXM0czaHJ3SU0&resourcekey=0-Gsw54gkOI-Crg5S-9wJZpg" Church.zip        # 693 MB
gd "0B-ePgl6HF260bHRNZTJnU1pWMVE&resourcekey=0-2CKvLKiIy9kSrxhYuw38bg" Courthouse.zip    # 1.1 GB
# Small per-scene files instead of the 6.25 GB zip (log, trans, json):
#   Meetingroom 1iJT9LC4raXaL1oE13-DnacImVl1QLdz0 1ZQ9g0g0VWrdmihj6PnU-KS3rYZxIf7zH 1Rsc5BPURtVvWhQIfZGQWh6M6QDfl76GW
#   Barn        19baFLY8jrnPoRp2FX2pkuKZA3gcR6mn9 1c3F2ZF46BFXzw7b4Kjc0eD5SoW4PhhXg 1ZMeO6gbenmfsb6kxWi-ZM1flOy9wd1-s
#   Church      1tzEBpBVxXY-Rtq3qpEOfBmr1QB2nvB3B 1OZoD-O0FPSDZEHPzH0SUkEawadtx4ofd 19CpnfWHtCUeQLfsKFiQa-a63JGF96fjX
#   Courthouse  1TXbrQpReAY62T8Z8plQTze-tzQKn4gyW 1tVymIeu0TprQqVoPZkgTPfvDz96BAKso 14jcIKCX9JME4NJ4O1m9bUoZ8cy4tyRvK
#   GT ply: Meetingroom "0B-ePgl6HF260Ty1QRGt3bmRMcVE&resourcekey=0-3eY6JXVmtYvS2CFF6klcIA" (1.2 GB)
#           Barn "0B-ePgl6HF260UEVoYTVFX0V1MXM&resourcekey=0-4yH5seXqNeaMtpBMozvVmw"
#           Church "0B-ePgl6HF260ZWhubWM4TWNvS3c&resourcekey=0-uhj_yYICuKLgLp0k7UPbcg"
#           Courthouse "0B-ePgl6HF260akNmMUdZNm5rMFk&resourcekey=0-Og6ph2LdImfFJmU9z-fgrQ"
# GOF preprocessed COLMAP data (no Church), 8.0 GB, plain HTTP:
# curl -fL -C - -o TNT_GOF.zip https://huggingface.co/datasets/ZehaoYu/gaussian-opacity-fields/resolve/main/TNT_GOF.zip
