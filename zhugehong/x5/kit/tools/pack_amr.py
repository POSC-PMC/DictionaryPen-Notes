"""Pack a Falcon .amr from a source directory.

Usage: python pack_amr.py <src_dir> <out.amr> [--name NAME] [--appid ID] [--version V]

Source dir layout:
    app.js index.js page.js icon.png [manifest.json]
    libs/*.so            (optional native modules, packaged as-is)

manifest.json is regenerated (or created) with cert size+md5 for the JS files.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import zipfile

CERT_FILES = ("index.js", "app.js", "page.js")
REQUIRED = ("app.js", "index.js", "page.js", "manifest.json", "icon.png")


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    src, out = os.path.abspath(argv[1]), os.path.abspath(argv[2])
    name = appid = version = None
    i = 3
    while i < len(argv):
        if argv[i] == "--name":
            name = argv[i + 1]; i += 2
        elif argv[i] == "--appid":
            appid = argv[i + 1]; i += 2
        elif argv[i] == "--version":
            version = argv[i + 1]; i += 2
        else:
            i += 1

    old = {}
    mpath = os.path.join(src, "manifest.json")
    if os.path.isfile(mpath):
        old = json.load(open(mpath, encoding="utf-8"))

    js = {fn: open(os.path.join(src, fn), "rb").read() for fn in CERT_FILES}
    manifest = {
        "appName": name or old.get("appName") or "X5 SDK Demo",
        "version": version or old.get("version") or "1.0.0",
        "appid": str(appid or old.get("appid") or "8002026121900007"),
        "icon": "icon.png",
        "quickjs": {"version": "20200705", "bigNum": False},
        "cert": {fn: {"size": len(js[fn]), "md5": hashlib.md5(js[fn]).hexdigest()}
                 for fn in CERT_FILES},
    }

    entries = []
    for fn in ("app.js", "index.js", "page.js"):
        entries.append((fn, js[fn]))
    entries.append(("manifest.json", json.dumps(manifest, ensure_ascii=False,
                                               indent=2).encode("utf-8")))
    icon = os.path.join(src, "icon.png")
    entries.append(("icon.png", open(icon, "rb").read() if os.path.isfile(icon)
                    else b""))

    libs_dir = os.path.join(src, "libs")
    if os.path.isdir(libs_dir):
        for fn in sorted(os.listdir(libs_dir)):
            if fn.endswith(".so"):
                entries.append(("libs/" + fn,
                                open(os.path.join(libs_dir, fn), "rb").read()))

    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    tmp = out + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for entry, data in entries:
            zf.writestr(entry, data)
    os.replace(tmp, out)

    with zipfile.ZipFile(out) as zf:
        names = zf.namelist()
        bad = [n for n in REQUIRED if n not in names]
        cert = json.loads(zf.read("manifest.json").decode("utf-8"))["cert"]
        mism = [n for n in CERT_FILES
                if cert[n]["md5"] != hashlib.md5(zf.read(n)).hexdigest()
                or cert[n]["size"] != len(zf.read(n))]
    print(json.dumps({"amr": out, "bytes": os.path.getsize(out),
                      "entries": names, "missing": bad, "cert_mismatch": mism,
                      "manifest": {k: manifest[k] for k in
                                   ("appName", "version", "appid")}},
                     ensure_ascii=False, indent=2))
    return 0 if not bad and not mism else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
