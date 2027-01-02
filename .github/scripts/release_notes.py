#!/usr/bin/env python3
"""Generate NusantaraPRJCT release notes + duplicate release detection."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API = "https://api.github.com"
COMPONENT_REPOS = {
    "kernel": "jrjmt/linux",
    "ksu": "jrjmt/KernelSU-Next",
    "scripts": "jrjmt/scripts",
    "ak3": "jrjmt/AnyKernel3",
}
COMPONENT_LABELS = {
    "kernel": "Kernel tree (`jrjmt/linux@a16`)",
    "ksu": "KernelSU-Next driver (`jrjmt/KernelSU-Next@dev`)",
    "scripts": "Build scripts (`jrjmt/scripts@main`)",
    "ak3": "Flash wrapper (`jrjmt/AnyKernel3@a16`)",
}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def api(url: str, token: str, raw: bool = False):
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "nusantaraprjct-changelog",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = resp.read()
            return body if raw else json.loads(body or b"null")
    except (urllib.error.HTTPError, urllib.error.URLError) as exc:
        print(f"::warning::API request failed ({url}): {exc}", file=sys.stderr)
        return None


def download_asset(asset: dict, token: str) -> bytes | None:
    url = asset.get("url", "")
    try:
        OPENER.open(
            urllib.request.Request(
                url,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/octet-stream",
                },
            ),
            timeout=60,
        )
    except urllib.error.HTTPError as exc:
        location = exc.headers.get("Location")
        if not location:
            return None
        with urllib.request.urlopen(location, timeout=120) as resp:
            return resp.read()
    except urllib.error.URLError:
        return None
    return None


def git(*args: str, default: str = "") -> str:
    try:
        return subprocess.check_output(["git", *args], text=True).strip()
    except subprocess.CalledProcessError:
        return default


def short(sha: str) -> str:
    return (sha or "")[:8] or "—"


def upstream_changes(old_state: dict, new_state: dict, token: str) -> tuple[list[str], list[str]]:
    table = [
        "| Component | Previous | Current | Status |",
        "|---|---|---|---|",
    ]
    details: list[str] = []
    old_comp = (old_state or {}).get("components", {})
    new_comp = new_state.get("components", {})

    for key, label in COMPONENT_LABELS.items():
        old_sha = (old_comp.get(key) or {}).get("sha", "")
        new_sha = (new_comp.get(key) or {}).get("sha", "")
        if not old_sha:
            status = "baseline"
        elif old_sha == new_sha:
            status = "unchanged"
        else:
            status = "**updated**"
        table.append(f"| {label} | `{short(old_sha)}` | `{short(new_sha)}` | {status} |")

        if old_sha and new_sha and old_sha != new_sha:
            slug = COMPONENT_REPOS[key]
            cmp_data = api(f"{API}/repos/{slug}/compare/{old_sha}...{new_sha}", token)
            details.append(f"### {label}")
            details.append("")
            details.append(f"`{short(old_sha)}` -> `{short(new_sha)}` — [diff](https://github.com/{slug}/compare/{old_sha}...{new_sha})")
            details.append("")
            commits = (cmp_data or {}).get("commits", []) or []
            if commits:
                for commit in commits[:25]:
                    msg = (commit.get("commit", {}).get("message") or "").splitlines()
                    subject = msg[0] if msg else "(no message)"
                    details.append(f"- `{commit.get('sha', '')[:8]}` {subject}")
                if len(commits) > 25:
                    details.append(f"- ... and {len(commits) - 25} more commits")
            else:
                details.append("- (commit details unavailable — see diff link above)")
            details.append("")
    return table, details


def repo_changes(prev_tag: str) -> list[str]:
    ignore_bot = ["--invert-grep", "--grep=^changelog:"]
    if prev_tag:
        raw = git(
            "log", "--no-merges", "--date=short", *ignore_bot,
            "--pretty=- `%h` %s _(%ad)_", f"{prev_tag}..HEAD",
        )
        if not raw:
            return ["- No changes in this CI repository since the previous release."]
        lines = raw.splitlines()
        if len(lines) > 40:
            lines = lines[:40] + [f"- ... and {len(lines) - 40} more commits"]
        return lines
    raw = git(
        "log", "--no-merges", "--date=short", *ignore_bot,
        "--pretty=- `%h` %s _(%ad)_", "-15",
    )
    return raw.splitlines() or ["- (history unavailable)"]


def read_source(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                data[k.strip()] = v.strip()
    return data


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dist", default="dist")
    parser.add_argument("--meta", default="dist/meta.json")
    parser.add_argument("--out", default="release-notes.md")
    parser.add_argument("--changelog", default="changelog-section.md")
    parser.add_argument("--repo", required=True)
    parser.add_argument("--run", required=True)
    parser.add_argument("--sha", required=True)
    parser.add_argument("--event", default="")
    parser.add_argument("--force", default="0")
    args = parser.parse_args()

    token = os.environ.get("GH_TOKEN", "")
    if not token:
        print("::error::GH_TOKEN is not available")
        sys.exit(1)

    dist = Path(args.dist)
    zips = sorted(dist.glob("*.zip"))
    if not zips:
        print("::error::No zip file found in artifact directory")
        sys.exit(1)
    zip_path = zips[0]
    checksums_path = dist / "checksums.txt"

    checksums = checksums_path.read_text().strip() if checksums_path.exists() else ""
    match = re.search(r"^([0-9a-f]{64})", checksums, re.M)
    new_sha = match.group(1) if match else ""
    if not new_sha:
        print("::error::Could not read zip sha256 from checksums.txt")
        sys.exit(1)

    meta = json.loads(Path(args.meta).read_text())
    old_state_path = Path(".upstream-state.json")
    old_state = json.loads(old_state_path.read_text()) if old_state_path.exists() else {}

    releases = api(f"{API}/repos/{args.repo}/releases?per_page=10", token) or []
    releases = [r for r in releases if not r.get("draft")]
    latest = releases[0] if releases else None
    duplicate = False
    if latest:
        asset = next((a for a in latest.get("assets", []) if a.get("name") == "checksums.txt"), None)
        if asset:
            blob = download_asset(asset, token)
            if blob:
                prev_match = re.search(rb"^([0-9a-f]{64})", blob, re.M)
                if prev_match and prev_match.group(1).decode() == new_sha:
                    duplicate = True
    if duplicate and args.force == "1":
        print("Zip matches latest release, but --force 1 -> publishing release anyway")
        duplicate = False

    prev_tag = git("describe", "--tags", "--abbrev=0", "--match", "nusantaraprjct-gs101-r*")
    table, details = upstream_changes(old_state, meta, token)
    ds = read_source(Path("configs/droidspaces.source"))

    date = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    sections: list[str] = [
        "**NusantaraPRJCT Kernel by JR** — gs101 (Pixel 6 / 6 Pro / 6a)",
        "",
        f"Build `run #{args.run}` · commit `{args.sha[:12]}` · event `{args.event}` · {date}",
        "",
        "### Upstream Summary",
        "",
        *table,
        "",
    ]
    if not old_state:
        sections.append("**Baseline** release — no previous upstream state to compare against.")
        sections.append("")
    elif details:
        sections.extend(["### Upstream Changes (Commit Details)", "", *details])
    else:
        sections.extend([
            "### Upstream Changes (Commit Details)",
            "",
            "No upstream SHA changes compared to the previous release.",
            "",
        ])

    sections.extend([
        "### Repository Changes",
        "",
        *repo_changes(prev_tag),
        "",
        "### Kernel Identity",
        "",
        "| Item | Value |",
        "|---|---|",
        f"| `uname -r` | `...{meta.get('localversion', '-NusantaraPRJCT')}` |",
        "| AnyKernel3 banner | `NusantaraPRJCT Kernel by JR` |",
        f"| SUSFS | `{meta.get('susfs', 'LKM (external)')}` |",
        f"| KernelSU-Next | `{meta.get('ksu_version', '—')}` |",
        f"| Clang | `{meta.get('clang', 'aosp-clang')}` |",
        f"| DroidSpaces | upstream `{short(ds.get('UPSTREAM_SHA', ''))}` · {ds.get('REQUIREMENTS_COUNT', '?')} requirements |",
        "",
    ])

    patches = meta.get("patches", [])
    if patches:
        sections.extend([
            "### Applied Patch Stack",
            "",
            "| Patch | sha256 |",
            "|---|---|",
            *[f"| `{p.get('file')}` | `{p.get('sha256', '')[:16]}...` |" for p in patches],
            "",
        ])

    sections.extend([
        "### Verify Before Flashing",
        "",
        "```bash",
        f"sha256sum {zip_path.name}   # must match the Checksum block below",
        f"unzip -p {zip_path.name} anykernel.sh | grep kernel.string",
        "#   -> kernel.string=NusantaraPRJCT Kernel by JR",
        "```",
        "",
        "AK3 device-check: `oriole` / `raven` / `bluejay` — other devices are rejected.",
        "",
        "### Checksum",
        "",
        "```",
        checksums,
        "```",
        "",
        "Credits: Reinazhard (scripts/AnyKernel3) · simonpunk (SUSFS) · tiann (KernelSU) · "
        "KernelSU-Next · osm0sis et al. (AnyKernel3) · ravindu644 (DroidSpaces) · AOSP (clang) — details: DOKUMENTASI.md",
        "",
    ])

    body = "\n".join(sections)
    Path(args.out).write_text(body)

    changelog = [
        f"## r{args.run} — {date}",
        "",
        f"Build `{args.sha[:12]}` · event `{args.event}` · `{zip_path.name}`",
        "",
        "| Component | Previous | Current |",
        "|---|---|---|",
    ]
    for row in table[2:]:
        cols = [c.strip() for c in row.strip("|").split("|")]
        if len(cols) >= 3:
            changelog.append(f"| {cols[0]} | {cols[1]} | {cols[2]} |")
    changelog.extend([
        "",
        *repo_changes(prev_tag),
        "",
        "```",
        checksums,
        "```",
        "",
    ])
    Path(args.changelog).write_text("\n".join(changelog))

    print(f"changelog: {args.out} ({len(body)} bytes) · duplicate={duplicate}")
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as fh:
            fh.write(f"duplicate={'true' if duplicate else 'false'}\n")
            fh.write(f"zip_sha={new_sha}\n")
            fh.write(f"zip_name={zip_path.name}\n")


if __name__ == "__main__":
    main()