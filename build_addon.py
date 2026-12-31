#!/usr/bin/env python3
"""Package an addon tree as an NVDA add-on (.nvda-addon is a zip of its contents).

Usage: python3 build_addon.py [path/to/addon]

That tree must already contain rom/ (the engine and voices) and the two
osp_host DLLs -- see README.md. This script only zips.
"""
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "addon")
DIST = os.path.join(HERE, "dist")

SKIP_DIRS = {"__pycache__", ".git"}
SKIP_FILES = {".DS_Store"}


def version():
    with open(os.path.join(ADDON, "manifest.ini"), encoding="utf-8") as f:
        for line in f:
            m = re.match(r"version\s*=\s*(\S+)", line)
            if m:
                return m.group(1)
    raise SystemExit("no version in manifest.ini")


#: Manifest keys NVDA requires to be a plain string. An unquoted value that
#: contains a comma is a *list* to configobj, and NVDA refuses the whole
#: bundle with "Manifest file has errors" -- which is exactly how 0.1 failed
#: to install on 2026-12-30 (the summary read "...speech code, with the
#: engine and voice data inside the add-on.").
STRING_KEYS = ("name", "summary", "description", "author", "url", "version")


def check_manifest():
    """Refuse to build a bundle NVDA would refuse to install."""
    try:
        import configobj
    except ImportError:
        print("configobj not available; skipping manifest check")
        return
    conf = configobj.ConfigObj(os.path.join(ADDON, "manifest.ini"), encoding="utf-8")
    bad = [k for k in STRING_KEYS if k in conf and not isinstance(conf[k], str)]
    if bad:
        raise SystemExit(
            "manifest.ini: %s parsed as a list, not a string. Quote the value "
            "(triple quotes) or remove the commas." % ", ".join(bad)
        )
    for k in STRING_KEYS:
        if k not in conf:
            raise SystemExit("manifest.ini: missing %r" % k)
    print("manifest OK: %s %s" % (conf["name"], conf["version"]))


def main():
    check_manifest()
    os.makedirs(DIST, exist_ok=True)
    out = os.path.join(DIST, "MacinTalk-OutSpoken-Voices-%s.nvda-addon" % version())
    count = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(ADDON):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for name in sorted(files):
                if name in SKIP_FILES:
                    continue
                full = os.path.join(root, name)
                rel = os.path.relpath(full, ADDON).replace(os.sep, "/")
                z.write(full, rel)
                count += 1
    print("%s: %d files, %.1f KB" % (out, count, os.path.getsize(out) / 1024.0))
    return out


if __name__ == "__main__":
    main()
