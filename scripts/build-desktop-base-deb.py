#!/usr/bin/env python3
"""Build banyux-desktop-base_<version>_all.deb and dist/SHA256SUMS.

Uses dpkg-deb when available (Ubuntu/Debian/CI) and falls back to a pure-Python
ar + gzip Debian package builder when run on non-Debian hosts (such as Arch Linux).
"""

import argparse
import gzip
import hashlib
import io
import os
import pathlib
import shutil
import subprocess
import tarfile
import time


REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def read_version() -> str:
    return (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(262144):
            h.update(chunk)
    return h.hexdigest()


def ar_member(name: str, data: bytes, mtime: int) -> bytes:
    header = (
        f"{name:<16}{mtime:<12}0     0     100644  {len(data):<10}`\n"
    ).encode("ascii")
    if len(header) != 60:
        raise ValueError(f"Invalid ar header length {len(header)} for {name}")
    pad = b"\n" if len(data) % 2 == 1 else b""
    return header + data + pad


def build_tar_gz(root_dir: pathlib.Path, mtime: int, include_root_dot: bool = True) -> bytes:
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=mtime) as gz:
        with tarfile.open(fileobj=gz, mode="w", format=tarfile.GNU_FORMAT) as tf:
            def reset_info(ti: tarfile.TarInfo) -> tarfile.TarInfo:
                ti.uid = 0
                ti.gid = 0
                ti.uname = "root"
                ti.gname = "root"
                ti.mtime = mtime
                return ti

            if include_root_dot:
                ti_dot = tarfile.TarInfo("./")
                ti_dot.type = tarfile.DIRTYPE
                ti_dot.mode = 0o755
                reset_info(ti_dot)
                tf.addfile(ti_dot)

            paths = sorted(root_dir.rglob("*"))
            for p in paths:
                rel = p.relative_to(root_dir).as_posix()
                arcname = f"./{rel}"
                ti = tf.gettarinfo(str(p), arcname=arcname)
                reset_info(ti)
                if p.is_dir():
                    tf.addfile(ti)
                else:
                    with open(p, "rb") as f:
                        tf.addfile(ti, fileobj=f)
    return buf.getvalue()


def stage_package_tree(pkg_root: pathlib.Path, version: str) -> int:
    configs = REPO_ROOT / "configs"
    copies = [
        (configs / "zsh" / "zshrc", pkg_root / "etc" / "skel" / ".zshrc", 0o644),
        (configs / "zsh" / "zshrc", pkg_root / "usr" / "share" / "banyux-os" / "zshrc", 0o644),
        (configs / "os-release", pkg_root / "usr" / "share" / "banyux-os" / "os-release", 0o644),
        (configs / "casper.conf", pkg_root / "usr" / "share" / "banyux-os" / "casper.conf", 0o644),
        (configs / "mimeapps.list", pkg_root / "usr" / "share" / "banyux-os" / "mimeapps.list", 0o644),
        (
            configs / "plymouth" / "banyux-os" / "banyux-os.plymouth",
            pkg_root / "usr" / "share" / "banyux-os" / "plymouth" / "banyux-os.plymouth",
            0o644,
        ),
        (
            configs / "plymouth" / "banyux-os" / "splash.script",
            pkg_root / "usr" / "share" / "banyux-os" / "plymouth" / "splash.script",
            0o644,
        ),
        (
            configs / "lightdm" / "60-banyux-session.conf",
            pkg_root / "usr" / "share" / "banyux-os" / "lightdm" / "60-banyux-session.conf",
            0o644,
        ),
        (
            configs / "lightdm" / "80-slick-greeter.conf",
            pkg_root / "usr" / "share" / "banyux-os" / "lightdm" / "80-slick-greeter.conf",
            0o644,
        ),
    ]

    total_bytes = 0
    for src, dst, mode in copies:
        if not src.is_file():
            raise FileNotFoundError(f"Missing source config: {src}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        os.chmod(dst, mode)
        total_bytes += dst.stat().st_size

    copyright_path = pkg_root / "usr" / "share" / "doc" / "banyux-desktop-base" / "copyright"
    copyright_path.parent.mkdir(parents=True, exist_ok=True)
    copyright_text = (
        "Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/\n"
        "Upstream-Name: banyux-os\n"
        "Source: https://github.com/muktiaji13/banyux-os\n\n"
        "Files: *\n"
        "Copyright: 2026 BANYUX Project Contributors\n"
        "License: GPL-3.0+\n"
        " On Debian and Ubuntu systems, the complete text of the GNU General\n"
        " Public License version 3 can be found in '/usr/share/common-licenses/GPL-3'.\n"
    )
    copyright_path.write_text(copyright_text, encoding="utf-8")
    os.chmod(copyright_path, 0o644)
    total_bytes += copyright_path.stat().st_size

    installed_kib = max(1, (total_bytes + 1023) // 1024)
    return installed_kib


def write_control_dir(control_dir: pathlib.Path, version: str, installed_kib: int) -> None:
    control_dir.mkdir(parents=True, exist_ok=True)
    control_text = (
        "Package: banyux-desktop-base\n"
        f"Version: {version}\n"
        "Architecture: all\n"
        "Maintainer: BANYUX Project <muktiaji13@users.noreply.github.com>\n"
        f"Installed-Size: {installed_kib}\n"
        "Depends: base-files\n"
        "Recommends: zsh, zsh-autosuggestions, zsh-syntax-highlighting\n"
        "Section: metapackages\n"
        "Priority: optional\n"
        "Homepage: https://github.com/muktiaji13/banyux-os\n"
        "Description: BANYUX OS desktop themes, Zsh shell config, and base templates\n"
        " Provides canonical BANYUX OS shell defaults (/etc/skel/.zshrc), Plymouth\n"
        " splash script templates, LightDM session policies, and OS release templates.\n"
    )
    control_path = control_dir / "control"
    control_path.write_text(control_text, encoding="utf-8")
    os.chmod(control_path, 0o644)


def build_deb(out_dir: pathlib.Path, version: str) -> pathlib.Path:
    stage_dir = out_dir / "_stage_deb"
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    pkg_root = stage_dir / "pkgroot"
    pkg_root.mkdir(parents=True, exist_ok=True)

    installed_kib = stage_package_tree(pkg_root, version)
    deb_path = out_dir / f"banyux-desktop-base_{version}_all.deb"
    if deb_path.exists():
        deb_path.unlink()

    if shutil.which("dpkg-deb"):
        debian_dir = pkg_root / "DEBIAN"
        write_control_dir(debian_dir, version, installed_kib)
        subprocess.run(
            ["dpkg-deb", "--root-owner-group", "-Zxz", "-b", str(pkg_root), str(deb_path)],
            check=True,
        )
    else:
        ctrl_root = stage_dir / "ctrlroot"
        write_control_dir(ctrl_root, version, installed_kib)
        mtime = int(time.time())
        control_tgz = build_tar_gz(ctrl_root, mtime, include_root_dot=True)
        data_tgz = build_tar_gz(pkg_root, mtime, include_root_dot=True)
        archive = (
            b"!<arch>\n"
            + ar_member("debian-binary", b"2.0\n", mtime)
            + ar_member("control.tar.gz", control_tgz, mtime)
            + ar_member("data.tar.gz", data_tgz, mtime)
        )
        deb_path.write_bytes(archive)

    shutil.rmtree(stage_dir)
    return deb_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Build BANYUX OS base configuration .deb package")
    parser.add_argument("--output-dir", default=str(REPO_ROOT / "dist"), help="Output directory")
    args = parser.parse_args()

    version = read_version()
    out_dir = pathlib.Path(args.output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    deb_path = build_deb(out_dir, version)

    for ext in ("sha256", "md5"):
        checksum_src = REPO_ROOT / "checksums" / f"banyux-os-{version}-amd64.{ext}"
        if checksum_src.is_file():
            shutil.copyfile(checksum_src, out_dir / checksum_src.name)

    sha_lines = []
    for p in sorted(out_dir.iterdir()):
        if p.is_file() and p.name != "SHA256SUMS":
            sha_lines.append(f"{sha256_file(p)}  {p.name}")
    (out_dir / "SHA256SUMS").write_text("\n".join(sha_lines) + "\n", encoding="utf-8")

    print(f"Built package: {deb_path} ({deb_path.stat().st_size} bytes)")
    print(f"Wrote checksums: {out_dir / 'SHA256SUMS'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
