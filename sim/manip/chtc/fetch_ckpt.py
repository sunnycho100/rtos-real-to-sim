"""Download an openpi checkpoint from the public gs://openpi-assets bucket over plain HTTPS (no gsutil or GCP auth).

  python fetch_ckpt.py pi05_libero [DEST]      files land in DEST/<name>/ (default ./ckpt)
"""
import json
import os
import sys
import urllib.parse
import urllib.request


def fetch(name, dest="ckpt"):
    pre, items, tok = f"checkpoints/{name}/", [], ""
    while True:
        u = (f"https://storage.googleapis.com/storage/v1/b/openpi-assets/o?prefix={pre}&fields=items(name,size),nextPageToken"
             + (f"&pageToken={tok}" if tok else ""))
        j = json.load(urllib.request.urlopen(u))
        items += j.get("items", [])
        tok = j.get("nextPageToken")
        if not tok:
            break
    for it in items:
        if it["name"].endswith("/"):
            continue
        out = os.path.join(dest, it["name"][len("checkpoints/"):])
        os.makedirs(os.path.dirname(out), exist_ok=True)
        urllib.request.urlretrieve("https://storage.googleapis.com/openpi-assets/" + urllib.parse.quote(it["name"]), out)
        assert os.path.getsize(out) == int(it["size"]), out
    print(len(items), "files", round(sum(int(i["size"]) for i in items) / 1e9, 2), "GB")


if __name__ == "__main__":
    fetch(sys.argv[1], *(sys.argv[2:3]))
