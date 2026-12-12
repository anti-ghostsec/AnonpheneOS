#!/usr/bin/env python3
"""Fetches the apps built into AnonpheneOS (vendor/anonphene/apps/apps.json).

    scripts/fetch-apps.py            download each pinned file, check it, put it in place
    scripts/fetch-apps.py --write    rewrite Android.bp and the user-type list from apps.json
    scripts/fetch-apps.py --bump     move every app to its newest GitHub release

Each app is a release file from its own anti-ghostsec repository. A download is kept only if its
SHA-256 matches the one pinned in apps.json, and (where apksigner is found) if its signing
certificate is the pinned one. The apps keep their own signatures, so each one's own updates
install over the built-in copy.

--bump reads each repository's newest release, downloads it, refuses it unless it's signed with
the pinned certificate (an app's key never changes), and writes the new tag and SHA-256 into
apps.json. Review the diff before committing.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APPS_DIR = ROOT / "vendor/anonphene/apps"
LIST = APPS_DIR / "apps.json"
SYSCONFIG = ROOT / "vendor/anonphene/sysconfig/anonphene-apps.xml"
GH = "https://github.com/anti-ghostsec"
UA = {"User-Agent": "anonphene-fetch-apps"}


def load():
    return json.loads(LIST.read_text())


def apksigner():
    """The apksigner command: APKSIGNER_JAR (run with java), APKSIGNER, or one on PATH."""
    jar = os.environ.get("APKSIGNER_JAR")
    if jar and Path(jar).is_file():
        return [os.environ.get("JAVA", "java"), "-jar", jar]
    for c in (os.environ.get("APKSIGNER"), shutil.which("apksigner")):
        if c and Path(c).exists():
            return [c]
    return None


def cert_of(signer, apk):
    r = subprocess.run(signer + ["verify", "--print-certs", "--min-sdk-version", "30", str(apk)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return None
    for line in r.stdout.splitlines():
        if "certificate SHA-256 digest:" in line:
            return line.rsplit(" ", 1)[-1].strip()
    return None


def download(url, dst):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=300) as r, open(dst, "wb") as f:
        shutil.copyfileobj(r, f)


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def fetch():
    signer = apksigner()
    if not signer:
        print("fetch-apps: apksigner not found; checking SHA-256 only (set APKSIGNER_JAR or APKSIGNER to check certificates too)")
    ok = True
    for app in load()["apps"]:
        for arch, f in app["apk"].items():
            dst = APPS_DIR / app["module"] / f"{arch}.apk"
            if dst.is_file() and sha256(dst) == f["sha256"]:
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            tmp = dst.with_suffix(".part")
            url = f"{GH}/{app['repo']}/releases/download/{app['tag']}/{f['file']}"
            try:
                download(url, tmp)
            except OSError as e:
                print(f"fetch-apps: {app['name']}: couldn't download {url}: {e}", file=sys.stderr)
                ok = False
                continue
            got = sha256(tmp)
            if got != f["sha256"]:
                tmp.unlink()
                print(f"fetch-apps: {app['name']} {arch}: SHA-256 {got} isn't the pinned one; not used",
                      file=sys.stderr)
                ok = False
                continue
            if signer and cert_of(signer, tmp) != app["cert"]:
                tmp.unlink()
                print(f"fetch-apps: {app['name']} {arch}: not signed with the pinned certificate; not used",
                      file=sys.stderr)
                ok = False
                continue
            tmp.replace(dst)
            print(f"fetch-apps: {app['name']} {app['tag']} ({arch})")
    return 0 if ok else 1


def blueprint(apps):
    out = ["// Made by scripts/fetch-apps.py --write from apps.json; edit that, not this.",
           "// The APKs are fetched (and checked) by scripts/fetch-apps.py before a build.", ""]
    for app in apps:
        out += ["android_app_import {",
                f'    name: "{app["module"]}",',
                "    product_specific: true,",
                "    presigned: true,",
                "    dex_preopt: {",
                "        enabled: false,",
                "    },"]
        if "any" in app["apk"]:
            out.append(f'    apk: "{app["module"]}/any.apk",')
        else:
            out.append("    arch: {")
            for arch in sorted(app["apk"]):
                out += [f"        {arch}: {{", f'            apk: "{app["module"]}/{arch}.apk",', "        },"]
            out.append("    },")
        out += ["}", ""]
    return "\n".join(out)


def sysconfig(apps):
    out = ['<?xml version="1.0" encoding="utf-8"?>',
           "<!-- Made by scripts/fetch-apps.py (with write) from apps/apps.json; edit that, not this.",
           "     Which side each built-in app is installed on: FULL is the main side, the PRIVATE",
           "     profile is the Secure Folder. -->",
           "<config>"]
    for app in apps:
        out.append(f'    <install-in-user-type package="{app["package"]}">')
        out += [f'        <install-in user-type="{w}" />' for w in app["where"]]
        out.append("    </install-in-user-type>")
    out.append("</config>")
    return "\n".join(out) + "\n"


def write():
    apps = load()["apps"]
    (APPS_DIR / "Android.bp").write_text(blueprint(apps))
    SYSCONFIG.write_text(sysconfig(apps))
    print("fetch-apps: wrote vendor/anonphene/apps/Android.bp and sysconfig/anonphene-apps.xml")
    return 0


def latest_tag(repo):
    """The newest release's tag, from where /releases/latest redirects."""
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    opener = urllib.request.build_opener(NoRedirect)
    try:
        opener.open(urllib.request.Request(f"{GH}/{repo}/releases/latest", headers=UA), timeout=60)
    except urllib.error.HTTPError as e:
        loc = e.headers.get("Location", "")
        if "/releases/tag/" in loc:
            return loc.rsplit("/releases/tag/", 1)[1]
    return None


def bump():
    signer = apksigner()
    if not signer:
        print("fetch-apps --bump: needs apksigner (or APKSIGNER=...) to check certificates", file=sys.stderr)
        return 1
    data = load()
    ok = True
    with tempfile.TemporaryDirectory() as d:
        for app in data["apps"]:
            tag = latest_tag(app["repo"])
            if not tag:
                print(f"fetch-apps --bump: {app['name']}: no latest release found", file=sys.stderr)
                ok = False
                continue
            if tag == app["tag"]:
                continue
            new = {}
            for arch, f in app["apk"].items():
                name = f["file"].replace(app["tag"].lstrip("v"), tag.lstrip("v"))
                tmp = Path(d) / name
                try:
                    download(f"{GH}/{app['repo']}/releases/download/{tag}/{name}", tmp)
                except OSError as e:
                    print(f"fetch-apps --bump: {app['name']}: {name}: {e}", file=sys.stderr)
                    break
                if cert_of(signer, tmp) != app["cert"]:
                    print(f"fetch-apps --bump: {app['name']} {tag}: another certificate; refused", file=sys.stderr)
                    break
                new[arch] = {"file": name, "sha256": sha256(tmp)}
            if len(new) != len(app["apk"]):
                ok = False
                continue
            print(f"fetch-apps --bump: {app['name']} {app['tag']} -> {tag}")
            app["tag"], app["apk"] = tag, new
    LIST.write_text(json.dumps(data, indent=2) + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    sys.exit({"": fetch, "--write": write, "--bump": bump}.get(arg, lambda: (print(__doc__), 2)[1])())
