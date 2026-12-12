#!/usr/bin/env python3
"""Checks every app and APEX in signed target files really carries one of your certificates.

    scripts/check-signed.py <signed target_files.zip> <key dir> <apksigner>

sign-gsi.sh runs this after signing. The build's own lists (META/apkcerts.txt, apexkeys.txt)
say which key each file *should* have; this reads the signature each file actually has, with
apksigner, and compares its certificate with the *.x509.pem certificates in the key dir (public
certificates only; private keys are never read). Files the lists mark PRESIGNED or EXTERNAL are
signed by their makers and are listed, not failed. Anything else not signed by you, or whose
signature can't be read, is an error: exit status 1.
"""

import base64
import hashlib
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

PARTITIONS = ("SYSTEM/", "SYSTEM_EXT/", "PRODUCT/", "VENDOR/", "ODM/")
DIGEST = re.compile(r"certificate SHA-256 digest: ([0-9a-f]{64})")


def cert_digests(key_dir):
    out = {}
    for pem in sorted(Path(key_dir).glob("*.x509.pem")):
        text = pem.read_text()
        body = re.search(r"-----BEGIN CERTIFICATE-----(.*?)-----END CERTIFICATE-----", text, re.S)
        if body:
            out[hashlib.sha256(base64.b64decode("".join(body.group(1).split()))).hexdigest()] = pem.name
    return out


def maker_signed(z):
    """Names the build's lists mark as signed by their makers."""
    names = set()
    for meta in ("META/apkcerts.txt", "META/apexkeys.txt"):
        if meta not in z.namelist():
            continue
        for line in z.read(meta).decode().splitlines():
            name = re.search(r'name="([^"]+)"', line)
            if name and re.search(r'(certificate|public_key)="(PRESIGNED|EXTERNAL)"', line):
                names.add(name.group(1))
    return names


def signers(apksigner, path):
    r = subprocess.run([apksigner, "verify", "--print-certs", "--min-sdk-version", "30", str(path)],
                       capture_output=True, text=True)
    return set(DIGEST.findall(r.stdout)) if r.returncode == 0 else None


def main(argv):
    if len(argv) != 4:
        print(__doc__, file=sys.stderr)
        return 2
    zip_path, key_dir, apksigner = argv[1:]
    mine = cert_digests(key_dir)
    if not mine:
        print(f"check-signed: no certificates in {key_dir}", file=sys.stderr)
        return 1
    bad, presigned, checked = [], [], 0
    with zipfile.ZipFile(zip_path) as z, tempfile.TemporaryDirectory() as d:
        maker = maker_signed(z)
        for name in z.namelist():
            if not name.startswith(PARTITIONS) or not name.endswith((".apk", ".apex", ".capex")):
                continue
            base = name.rsplit("/", 1)[-1]
            f = Path(d) / "f"
            f.write_bytes(z.read(name))
            found = signers(apksigner, f)
            if found is None and name.endswith(".capex"):
                # A compressed APEX: its signature is on the APEX inside.
                with zipfile.ZipFile(f) as inner:
                    if "original_apex" in inner.namelist():
                        f.write_bytes(inner.read("original_apex"))
                        found = signers(apksigner, f)
            checked += 1
            if found and found <= set(mine):  # (an empty set never passes)
                continue
            if base in maker:
                presigned.append(base)
                continue
            why = ("signature can't be read" if found is None else
                   "no signer" if not found else "signed by " + ", ".join(sorted(found - set(mine))))
            bad.append(f"{name}: {why}")
    print(f"check-signed: {checked} apps and APEXes checked, {len(presigned)} signed by their makers")
    for b in bad:
        print(f"  NOT YOURS  {b}", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
