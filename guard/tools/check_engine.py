# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare the pinned Android engine inputs with signed Termux metadata. Never install anything."""
import argparse
import bz2
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.request

TOOL = Path(__file__).resolve()
BASE = TOOL.parents[3] / "build-inputs" / "termux"
REPO = "https://packages.termux.dev/apt/termux-main/dists/stable/"
FINGERPRINT = "CC72CF8BA7DBFA0182877D045A897D96E57CF20C"
ARCHES = ("aarch64", "x86_64")
LOCK = json.loads(TOOL.with_name("native.lock.json").read_text("utf-8"))
MAX_RELEASE = 1024 * 1024
MAX_COMPRESSED = 8 * 1024 * 1024
MAX_INDEX = 48 * 1024 * 1024
REVIEW_AGE = timedelta(hours=72)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def local(name):
    data = (BASE / name).read_bytes()
    require(digest(data) == LOCK[name], "Frozen input changed: " + name)
    return data


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("Unexpected repository redirect")


def fetch(name, limit):
    req = urllib.request.Request(REPO + name, headers={
        "User-Agent": "nu-Guard-Maintainer/0.2", "Cache-Control": "no-cache"})
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=40) as response:
        require(response.status == 200 and response.geturl() == REPO + name, "Unexpected response")
        raw = response.read(limit + 1)
    require(0 < len(raw) <= limit, "Metadata length out of bounds")
    return raw


def validate_date(date, lower, now):
    require(date.tzinfo is not None, "Repository date has no time zone")
    require(date >= lower, "Repository predates the frozen release")
    require(date <= now + timedelta(minutes=10), "Future repository date, check clock")
    require(now - date <= REVIEW_AGE, "Repository older than 72 h, cannot confirm current versions")


def authenticated(raw, gpgv):
    require(0 < len(raw) <= MAX_RELEASE, "Invalid release size")
    # Use the same signed bytes for validation and parsing. Only process the authenticated cleartext.
    key = "termux-autobuilds.gpg"
    local(key)
    result = subprocess.run([gpgv, "--keyring", str(BASE / key),
                             "--status-fd", "2", "--output", "-", "-"],
                            input=raw, capture_output=True, timeout=30)
    status = result.stderr.decode("utf-8", "replace")
    found = re.findall(r"^\[GNUPG:\] VALIDSIG ([A-F0-9]+) ", status, re.M)
    require(result.returncode == 0 and found == [FINGERPRINT], "Termux signature unavailable or invalid")
    require(not re.search(r"^\[GNUPG:\] (?:EXPKEYSIG|EXPSIG|REVKEYSIG|BADSIG|ERRSIG) ", status, re.M),
            "Signing key or signature requires review")
    payload = result.stdout.decode("utf-8").replace("\r\n", "\n")
    for field in ("Origin: termux-main stable", "Suite: stable", "Codename: stable", "Components: main"):
        require(payload.splitlines().count(field) == 1, "Unexpected repository identity")
    date = re.findall(r"^Date: (.+)$", payload, re.M)
    require(len(date) == 1, "Missing or ambiguous publication time")
    stamp = parsedate_to_datetime(date[0])
    require(stamp.tzinfo is not None, "Missing repository time zone")
    return payload, stamp.astimezone(timezone.utc)


# The 12:25 UTC repository retained these four exact older rows alongside
# the newly reviewed versions. Never pick based on package order alone.
# Include all fields in the hash so a changed alternate needs a fresh review.
RETAINED = {
    ('aarch64', 'libnghttp3'): ('1.20.0', '1.19.0', '3544b30aea5ac903e9af91ece94554f84522160faf79d4b46745842fdd1d3590'),
    ('aarch64', 'libngtcp2'): ('1.27.0', '1.26.0-1', 'ec5a582122a9717e1c6202f92a32ca148a89f8e9dad1cf2f26b137cc55da3a42'),
    ('x86_64', 'libnghttp3'): ('1.20.0', '1.19.0', '48f2d7befc3647bc4ec61fb0c5b02f1239ee70d0de44ca78398ee39a6b922221'),
    ('x86_64', 'libngtcp2'): ('1.27.0', '1.26.0-1', '8894c6683dea80d35f104e4b224596aac06d1f399c69d323a2e096814b62c805'),
}


def choose(arch, pin, rows):
    """Recognise only a unique candidate or a specifically reviewed pair."""
    name = pin['Package']
    require(arch in ARCHES and rows and all(r.get('Package') == name for r in rows),
            'Wrong candidate set')
    if len(rows) == 1:
        row = rows[0]
    else:
        why = 'Multiple candidates for ' + name + ', manual review needed'
        rule = RETAINED.get((arch, name))
        require(len(rows) == 2 and rule is not None, why)
        current, previous, recorded = rule
        require(current == pin['Version'], why)
        selected = [r for r in rows if all(r.get(k) == v for k, v in pin.items())]
        older = [r for r in rows if r.get('Version') == previous]
        require(len(selected) == len(older) == 1, why)
        serial = json.dumps(older[0], sort_keys=True, separators=(',', ':')).encode('utf-8')
        require(digest(serial) == recorded, why)
        row = selected[0]
    require(row.get('Architecture') in (arch, 'all'), 'Unexpected package ABI for ' + name)
    require(re.fullmatch(r'[a-zA-Z0-9.+:~_-]{1,120}', row.get('Version', '')), 'Bad version field')
    require(re.fullmatch('[a-f0-9]{64}', row.get('SHA256', '')), 'Invalid package digest')
    require(re.fullmatch('[1-9][0-9]{0,9}', row.get('Size', '')), 'Invalid package size')
    filename = row.get('Filename', '')
    require(re.fullmatch(r'pool/main/[a-zA-Z0-9+.%~:/_-]+\.deb', filename) and '..' not in filename,
            'Invalid package path')
    return row


def catalog(payload, arch, read):
    require(arch in ARCHES, "Unexpected architecture")
    name = "main/binary-" + arch + "/Packages.bz2"
    expected = re.findall(r"^ ([0-9a-f]{64}) +(\d+) " + re.escape(name) + "$", payload, re.M)
    require(len(expected) == 1, "Ambiguous signed package index")
    sha, size = expected[0]
    size = int(size)
    require(0 < size <= MAX_COMPRESSED, "Unexpected index size")
    data = read(name, size)
    require(len(data) == size and digest(data) == sha, "Index differs from signed release. Retry later.")
    dec = bz2.BZ2Decompressor()
    body = dec.decompress(data, max_length=MAX_INDEX + 1)
    require(len(body) <= MAX_INDEX and dec.eof and not dec.unused_data, "Truncated or oversized index")
    packages = {}
    plan = json.loads(local(arch + ".json"))
    wanted = {p["Package"]: p for p in plan}
    require(len(wanted) == len(plan) == 27, "Unexpected frozen package count")
    for packet in body.decode("utf-8").split("\n\n"):
        if not packet.strip():
            continue
        fields = [line.split(": ", 1) for line in packet.splitlines()
                  if not line.startswith(" ") and ": " in line]
        if not any(k == "Package" and v in wanted for k, v in fields):
            continue
        row = dict(fields)
        require(len(fields) == len(row), "Duplicate field in selected package")
        packages.setdefault(row["Package"], []).append(row)
    return {pkg: choose(arch, wanted[pkg], rows) for pkg, rows in packages.items()}


def compare(plan, items):
    changes = []
    for pin in plan:
        name = pin["Package"]
        row = items.get(name)
        if row is None:
            changes.append((name, pin["Version"], "missing"))
        elif any(row.get(k) != v for k, v in pin.items()):
            v = row.get("Version", "")
            require(re.fullmatch(r"[a-zA-Z0-9.+:~_-]{1,120}", v), "Invalid package version")
            changes.append((name, pin["Version"], v if v != pin["Version"] else v + " (metadata changed)"))
    return changes


def check(gpgv, online):
    baseline, stamp = authenticated(local("InRelease.latest"), gpgv)
    print("Signing key:", FINGERPRINT)
    print("Frozen repository:", stamp.isoformat())
    plans = {}
    for arch in ARCHES:
        plans[arch] = json.loads(local(arch + ".json"))
        ref = catalog(baseline, arch, lambda name, size: local(arch + ".bz2"))
        require(not compare(plans[arch], ref), "Frozen package selection failed authentication")
        print(arch, len(plans[arch]), "frozen records verified, ClamAV", ref["clamav"]["Version"])
    if not online:
        print("Offline verification only. No statement about newer packages.")
        return 0
    data = fetch("InRelease", MAX_RELEASE)
    release, current = authenticated(data, gpgv)
    validate_date(current, stamp, datetime.now(timezone.utc))
    print("Online repository:", current.isoformat(), digest(data))
    count = 0
    for arch in ARCHES:
        latest = catalog(release, arch, fetch)
        diff = compare(plans[arch], latest)
        print(arch, "ClamAV", latest.get("clamav", {}).get("Version", "missing"))
        for name, old, new in diff:
            print("REVIEW", arch, name, old, "->", new)
        count += len(diff)
    if count:
        print("Review changes before rebuilding and signing. Nothing was installed.")
        return 2
    print("All pinned package records match this signed snapshot. No device or definition check was made.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gpgv", default=shutil.which("gpgv"), help="Path to trusted GnuPG gpgv")
    parser.add_argument("--online", action="store_true", help="Contact the official repository over HTTPS")
    opts = parser.parse_args()
    if not opts.gpgv:
        parser.error("Pass --gpgv with a trusted gpgv program")
    try:
        return check(Path(opts.gpgv).resolve(strict=True), opts.online)
    except (OSError, ValueError, UnicodeError, KeyError, TypeError, subprocess.SubprocessError) as error:
        print("Unconfirmed:", error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
