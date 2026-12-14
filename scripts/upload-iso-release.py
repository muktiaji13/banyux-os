#!/usr/bin/env python3
"""Verify and upload a BANYUX OS ISO asset to a GitHub Release.

Uses direct streaming 256 KiB HTTPS uploads against uploads.github.com (automatically
reading token from GITHUB_TOKEN or `gh auth token`) with real-time progress (%, MiB,
live speed, average speed, ETA) and Linux TCP_USER_TIMEOUT stall detection so dropped
mobile connections fail cleanly within 45 seconds instead of hanging on a spinner.
"""

import argparse
import hashlib
import http.client
import json
import mimetypes
import os
import pathlib
import shutil
import socket
import subprocess
import time
import urllib.parse


GITHUB_ASSET_LIMIT_BYTES = 2 * 1024 * 1024 * 1024  # 2,147,483,648 bytes (2.0 GiB)
TCP_USER_TIMEOUT_OPT = 18  # Linux <netinet/tcp.h> TCP_USER_TIMEOUT
STALL_TIMEOUT_SEC = 45
REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def compute_digests(path: pathlib.Path) -> tuple[str, str]:
    sha = hashlib.sha256()
    md5 = hashlib.md5()
    with open(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            sha.update(chunk)
            md5.update(chunk)
    return sha.hexdigest(), md5.hexdigest()


def load_expected_digest(path: pathlib.Path) -> str:
    tokens = path.read_text(encoding="utf-8").strip().split()
    if not tokens:
        raise ValueError(f"Empty checksum file: {path}")
    return tokens[0].lower()


def resolve_token(cli_token: str) -> str:
    tok = cli_token.strip()
    if tok:
        return tok
    if shutil.which("gh"):
        proc = subprocess.run(
            ["gh", "auth", "token"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            check=False,
        )
        if proc.returncode == 0:
            tok = proc.stdout.strip()
            if tok:
                return tok
    return ""


def configure_tcp_stall_protection(sock: socket.socket | None) -> None:
    if sock is None:
        return
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
    except OSError:
        pass
    try:
        sock.setsockopt(socket.IPPROTO_TCP, TCP_USER_TIMEOUT_OPT, STALL_TIMEOUT_SEC * 1000)
    except OSError:
        pass


def api_request(
    method: str, path: str, token: str, body: dict | None = None
) -> tuple[int, dict | list | None]:
    conn = http.client.HTTPSConnection("api.github.com", timeout=STALL_TIMEOUT_SEC)
    headers = {
        "User-Agent": "banyux-os-release-uploader/1.1",
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    payload = None
    if body is not None:
        payload = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    conn.request(method, path, body=payload, headers=headers)
    resp = conn.getresponse()
    raw = resp.read().decode("utf-8", "replace")
    conn.close()
    parsed = json.loads(raw) if raw.strip() else None
    return resp.status, parsed


def ensure_release(repo: str, tag: str, token: str) -> dict:
    status, data = api_request(
        "GET", f"/repos/{repo}/releases/tags/{urllib.parse.quote(tag)}", token
    )
    if status == 200 and isinstance(data, dict):
        return data
    if status != 404:
        raise RuntimeError(f"GitHub API error checking release {tag}: HTTP {status} {data}")

    notes_file = REPO_ROOT / "packaging" / "release" / f"RELEASE_NOTES_{tag}.md"
    notes = (
        notes_file.read_text(encoding="utf-8")
        if notes_file.is_file()
        else f"BANYUX OS {tag}"
    )
    status, data = api_request(
        "POST",
        f"/repos/{repo}/releases",
        token,
        body={
            "tag_name": tag,
            "name": f"BANYUX OS {tag}",
            "body": notes,
            "draft": False,
            "prerelease": False,
        },
    )
    if status not in (200, 201) or not isinstance(data, dict):
        raise RuntimeError(f"Failed to create release {tag}: HTTP {status} {data}")
    return data


def format_eta(seconds: float) -> str:
    if seconds < 0 or seconds > 86400 * 7:
        return "--"
    secs = int(round(seconds))
    mins, rem_s = divmod(secs, 60)
    hours, rem_m = divmod(mins, 60)
    if hours > 0:
        return f"{hours}h{rem_m:02d}m"
    return f"{mins}m{rem_s:02d}s"


def stream_upload_asset(upload_url_template: str, asset_path: pathlib.Path, token: str) -> dict:
    base_url = upload_url_template.split("{", 1)[0]
    encoded_name = urllib.parse.quote(asset_path.name)
    full_url = f"{base_url}?name={encoded_name}"
    parsed = urllib.parse.urlparse(full_url)

    size = asset_path.stat().st_size
    ctype, _ = mimetypes.guess_type(asset_path.name)
    if asset_path.suffix == ".iso":
        ctype = "application/x-iso9660-image"
    elif not ctype:
        ctype = "application/octet-stream"

    conn = http.client.HTTPSConnection(parsed.netloc, timeout=STALL_TIMEOUT_SEC)
    conn.connect()
    configure_tcp_stall_protection(conn.sock)

    request_path = f"{parsed.path}?{parsed.query}" if parsed.query else parsed.path
    conn.putrequest("POST", request_path)
    conn.putheader("Host", parsed.netloc)
    conn.putheader("User-Agent", "banyux-os-release-uploader/1.1")
    conn.putheader("Accept", "application/vnd.github+json")
    conn.putheader("Authorization", f"Bearer {token}")
    conn.putheader("Content-Type", ctype)
    conn.putheader("Content-Length", str(size))
    conn.endheaders()

    sent = 0
    started = time.monotonic()
    last_report = started
    last_sent = 0
    chunk_size = 256 * 1024

    try:
        with open(asset_path, "rb") as f:
            while chunk := f.read(chunk_size):
                conn.send(chunk)
                sent += len(chunk)
                now = time.monotonic()
                dt = now - last_report
                if dt >= 1.5 or sent == size:
                    total_elapsed = max(now - started, 0.001)
                    avg_bps = sent / total_elapsed
                    live_bps = (sent - last_sent) / max(dt, 0.001)
                    avg_mbs = avg_bps / (1024 * 1024)
                    live_mbs = live_bps / (1024 * 1024)
                    pct = (sent / size * 100.0) if size > 0 else 100.0
                    eta_str = format_eta((size - sent) / avg_bps) if avg_bps > 1024 else "--"
                    print(
                        f"\rUploading {asset_path.name}: {pct:6.2f}% "
                        f"({sent / (1024**2):.1f}/{size / (1024**2):.1f} MiB) | "
                        f"Live: {live_mbs:.2f} MiB/s | Avg: {avg_mbs:.2f} MiB/s | ETA: {eta_str}   ",
                        end="",
                        flush=True,
                    )
                    last_report = now
                    last_sent = sent
        print()
    except (OSError, http.client.HTTPException) as exc:
        print()
        conn.close()
        raise SystemExit(
            f"ERROR: Upload stalled or disconnected after {sent:,}/{size:,} bytes ({exc}).\n"
            "Check your Wi-Fi/hotspot connection and re-run this script."
        ) from exc

    resp = conn.getresponse()
    raw = resp.read().decode("utf-8", "replace")
    conn.close()
    if resp.status not in (200, 201):
        raise RuntimeError(f"Upload failed for {asset_path.name}: HTTP {resp.status} {raw}")
    return json.loads(raw)


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify & upload BANYUX OS ISO to GitHub Releases")
    parser.add_argument("--repo", default="muktiaji13/banyux-os", help="GitHub owner/repo")
    parser.add_argument("--tag", default=None, help="Release tag (default: v<VERSION>)")
    parser.add_argument("--iso", required=True, help="Path to banyux-os-*.iso file")
    parser.add_argument(
        "--checksum-dir",
        default=str(REPO_ROOT / "checksums"),
        help="Directory containing .sha256/.md5",
    )
    parser.add_argument(
        "--token",
        default=os.environ.get("GITHUB_TOKEN", ""),
        help="GitHub PAT (defaults to GITHUB_TOKEN env or `gh auth token`)",
    )
    parser.add_argument(
        "--no-clobber",
        action="store_true",
        help="Fail instead of replacing existing same-named assets",
    )
    parser.add_argument(
        "--skip-hash-check",
        action="store_true",
        help="Skip local SHA-256/MD5 read pass before starting the upload",
    )
    parser.add_argument(
        "--use-gh-cli",
        action="store_true",
        help="Use `gh release upload` instead of the direct streaming uploader",
    )
    parser.add_argument(
        "--force-http",
        action="store_true",
        help="Deprecated no-op (direct HTTP streaming is now the default)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Verify size and checksums only without uploading",
    )
    args = parser.parse_args()

    version = (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()
    tag = args.tag or f"v{version}"
    iso_path = pathlib.Path(args.iso).expanduser().resolve()
    if not iso_path.is_file():
        raise SystemExit(f"ERROR: ISO file not found: {iso_path}")

    size = iso_path.stat().st_size
    gib = size / (1024**3)
    headroom = GITHUB_ASSET_LIMIT_BYTES - size
    print(f"Target Repo : {args.repo} (tag {tag})")
    print(f"ISO Path    : {iso_path}")
    print(f"Exact Size  : {size:,} bytes ({gib:.4f} GiB)")
    if size >= GITHUB_ASSET_LIMIT_BYTES:
        raise SystemExit(
            f"ERROR: {iso_path.name} ({size:,} bytes) reaches/exceeds GitHub Releases' "
            f"2.0 GiB ({GITHUB_ASSET_LIMIT_BYTES:,} bytes) asset cap. Upload to SourceForge or split the image."
        )
    print(f"Size Limit  : PASS ({headroom:,} bytes under 2.0 GiB GitHub cap)")

    checksum_dir = pathlib.Path(args.checksum_dir).resolve()
    sha_sidecar = checksum_dir / f"{iso_path.stem}.sha256"
    md5_sidecar = checksum_dir / f"{iso_path.stem}.md5"
    if not sha_sidecar.is_file():
        sha_sidecar = iso_path.with_suffix(".sha256")
    if not md5_sidecar.is_file():
        md5_sidecar = iso_path.with_suffix(".md5")

    if args.skip_hash_check:
        print("Checksums   : Skipped (--skip-hash-check)")
    else:
        print("Computing SHA-256 and MD5 checksums...")
        actual_sha, actual_md5 = compute_digests(iso_path)
        print(f"SHA-256     : {actual_sha}")
        print(f"MD5         : {actual_md5}")
        if sha_sidecar.is_file():
            expected_sha = load_expected_digest(sha_sidecar)
            if actual_sha != expected_sha:
                raise SystemExit(
                    f"ERROR: SHA-256 mismatch vs {sha_sidecar}: expected {expected_sha}, got {actual_sha}"
                )
            print(f"SHA-256 Ref : MATCH ({sha_sidecar.name})")
        if md5_sidecar.is_file():
            expected_md5 = load_expected_digest(md5_sidecar)
            if actual_md5 != expected_md5:
                raise SystemExit(
                    f"ERROR: MD5 mismatch vs {md5_sidecar}: expected {expected_md5}, got {actual_md5}"
                )
            print(f"MD5 Ref     : MATCH ({md5_sidecar.name})")

    if args.dry_run:
        print("DRY_RUN_OK")
        return 0

    assets_to_upload = [iso_path]
    for sidecar in (sha_sidecar, md5_sidecar):
        if sidecar.is_file():
            assets_to_upload.append(sidecar)

    if args.use_gh_cli and not args.force_http:
        if not shutil.which("gh"):
            raise SystemExit("ERROR: --use-gh-cli was passed, but `gh` is not installed.")
        cmd = [
            "gh",
            "release",
            "upload",
            tag,
            *[str(p) for p in assets_to_upload],
            "--repo",
            args.repo,
        ]
        if not args.no_clobber:
            cmd.append("--clobber")
        print("Uploading via GitHub CLI:", " ".join(cmd))
        subprocess.run(cmd, check=True)
        return 0

    token = resolve_token(args.token)
    if not token:
        raise SystemExit(
            "ERROR: No GitHub token found (`GITHUB_TOKEN` not set and `gh auth token` unavailable).\n"
            "Either run `gh auth login` or export a PAT with 'contents:write' permission:\n"
            "  export GITHUB_TOKEN=ghp_...\n"
            f"  python3 {pathlib.Path(__file__).name} --iso {iso_path}"
        )

    release = ensure_release(args.repo, tag, token)
    existing_assets = {a["name"]: a["id"] for a in release.get("assets", [])}
    for asset in assets_to_upload:
        if asset.name in existing_assets:
            if args.no_clobber:
                raise SystemExit(
                    f"ERROR: Asset '{asset.name}' already exists on {tag} and --no-clobber was set."
                )
            print(f"Removing existing asset '{asset.name}' on {tag}...")
            del_status, del_body = api_request(
                "DELETE",
                f"/repos/{args.repo}/releases/assets/{existing_assets[asset.name]}",
                token,
            )
            if del_status not in (200, 204):
                raise RuntimeError(
                    f"Failed deleting existing asset {asset.name}: HTTP {del_status} {del_body}"
                )
        res = stream_upload_asset(release["upload_url"], asset, token)
        print(f"Uploaded    : {res.get('browser_download_url')}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
