"""Replace machine-specific personal paths with portable ones before anything is pushed to the public repo.

  python harness/scrub_private.py [ROOT]    rewrite tracked text files under ROOT (default: repo root); prints changed files
  python harness/scrub_private.py --check   exit 1 if any tracked file still holds a personal path
Artifacts live under ~/rtos-artifacts (on the lead's Mac a link to the team Drive folder); CHTC paths use the login name.
"""
import os
import re
import subprocess
import sys

RULES = [
    (re.compile(r"~/Library/CloudStorage/GoogleDrive-[^/\"'`]+/My Drive/rtos-artifacts"), "~/rtos-artifacts"),
    (re.compile(r"/Users/[^/]+/Library/CloudStorage/GoogleDrive-[^/\"'`]+/My Drive/rtos-artifacts"), "~/rtos-artifacts"),
    (re.compile(r"`rtos-artifacts/` on the \w+ Drive"), "`~/rtos-artifacts` (a link to the team Drive folder)"),
    (re.compile(r"rtos-artifacts/` in the \w+ Drive"), "rtos-artifacts/` in the team Drive"),
]
STAGING = re.compile(r"(/staging/s/)(?![$])[a-z][a-z0-9]+(?=/)")


def scrub_text(text, path):
    for pat, rep in RULES:
        text = pat.sub(rep, text)
    # .sub: expanded at submit time. Elsewhere $(id -un): $USER is empty inside HTCondor jobs (lesson P54).
    user = "$ENV(USER)" if path.endswith(".sub") else "$(id -un)"
    return STAGING.sub(lambda m: m.group(1) + user, text)


def tracked(root):
    out = subprocess.run(["git", "-C", root, "ls-files", "-z"], capture_output=True, text=True).stdout
    return [p for p in out.split("\0") if p]


def main(argv):
    check = "--check" in argv
    args = [a for a in argv if a != "--check"]
    root = args[0] if args else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    bad = []
    for rel in tracked(root):
        if rel.endswith("scrub_private.py") or rel.startswith("sim/mujoco_houses/"):
            continue
        p = os.path.join(root, rel)
        try:
            with open(p, encoding="utf-8") as f:
                text = f.read()
        except (UnicodeDecodeError, IsADirectoryError, FileNotFoundError):
            continue
        new = scrub_text(text, rel)
        if new != text:
            bad.append(rel)
            if not check:
                with open(p, "w", encoding="utf-8") as f:
                    f.write(new)
    print("\n".join(bad))
    return 1 if (check and bad) else 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        assert scrub_text('A = "~/Library/CloudStorage/GoogleDrive-x@y.com/My Drive/rtos-artifacts"', "a.py") == 'A = "~/rtos-artifacts"'
        assert scrub_text("file:///staging/s/jdoe7/rtos/a.sif", "j.sub") == "file:///staging/s/$ENV(USER)/rtos/a.sif"
        assert scrub_text("mv a /staging/s/jdoe7/rtos/", "b.sh") == "mv a /staging/s/$(id -un)/rtos/"
        assert scrub_text("/staging/s/$(id -un)/rtos/", "b.sh") == "/staging/s/$(id -un)/rtos/"
        print("ok")
    else:
        sys.exit(main(sys.argv[1:]))
