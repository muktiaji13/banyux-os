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

    plymouth_dir = configs / "plymouth" / "banyux-os"
    plymouth_dst = pkg_root / "usr" / "share" / "banyux-os" / "plymouth"
    theme_dst = pkg_root / "usr" / "share" / "plymouth" / "themes" / "banyux-os"
    plymouth_files = [
        plymouth_dir / "banyux-os.plymouth",
        plymouth_dir / "splash.script",
        *sorted(plymouth_dir.glob("*.png")),
    ]
    for target_dir in (plymouth_dst, theme_dst):
        copies.extend((src, target_dir / src.name, 0o644) for src in plymouth_files)

    total_bytes = 0
    for src, dst, mode in copies:
        if not src.is_file():
            raise FileNotFoundError(f"Missing source config: {src}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        os.chmod(dst, mode)
        total_bytes += dst.stat().st_size

    hook_path = (
        pkg_root / "usr" / "share" / "initramfs-tools" / "hooks" / "banyux-plymouth-label"
    )
    hook_path.parent.mkdir(parents=True, exist_ok=True)
    hook_text = (
        "#!/bin/sh\n"
        "PREREQ=\"plymouth\"\n"
        "prereqs()\n"
        "{\n"
        "    echo \"$PREREQ\"\n"
        "}\n"
        "case $1 in\n"
        "prereqs)\n"
        "    prereqs\n"
        "    exit 0\n"
        "    ;;\n"
        "esac\n"
        "\n"
        ". /usr/share/initramfs-tools/hook-functions\n"
        "\n"
        "PANGO_SO=\"/usr/lib/x86_64-linux-gnu/plymouth/label-pango.so\"\n"
        "if [ ! -e \"${DESTDIR}${PANGO_SO}\" ] && [ -f \"${PANGO_SO}\" ]; then\n"
        "    copy_exec \"${PANGO_SO}\" /usr/lib/x86_64-linux-gnu/plymouth/\n"
        "fi\n"
    )
    hook_path.write_text(hook_text, encoding="utf-8")
    os.chmod(hook_path, 0o755)
    total_bytes += hook_path.stat().st_size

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
        "Suggests: plymouth, plymouth-label, initramfs-tools\n"
        "Section: metapackages\n"
        "Priority: optional\n"
        "Homepage: https://github.com/muktiaji13/banyux-os\n"
        "Description: BANYUX OS desktop themes, animated Plymouth splash, and base configs\n"
        " Installs the animated BANYUX OS Plymouth boot splash, initramfs label hook,\n"
        " shell defaults (/etc/skel/.zshrc), LightDM policies, and OS release templates.\n"
    )
    control_path = control_dir / "control"
    control_path.write_text(control_text, encoding="utf-8")
    os.chmod(control_path, 0o644)

    postinst_text = (
        "#!/bin/sh\n"
        "set -e\n"
        "if [ \"$1\" = \"configure\" ]; then\n"
        "    if command -v update-alternatives >/dev/null 2>&1 && [ -f /usr/share/plymouth/themes/banyux-os/banyux-os.plymouth ]; then\n"
        "        update-alternatives --install \\\n"
        "            /usr/share/plymouth/themes/default.plymouth default.plymouth \\\n"
        "            /usr/share/plymouth/themes/banyux-os/banyux-os.plymouth 200 || true\n"
        "        update-alternatives --set \\\n"
        "            default.plymouth /usr/share/plymouth/themes/banyux-os/banyux-os.plymouth || true\n"
        "    fi\n"
        "    if command -v update-initramfs >/dev/null 2>&1 && [ -d /boot ]; then\n"
        "        if ls /boot/initrd.img-* >/dev/null 2>&1; then\n"
        "            update-initramfs -u -k all 2>/dev/null || update-initramfs -u || true\n"
        "        fi\n"
        "    fi\n"
        "fi\n"
        "exit 0\n"
    )
    postinst_path = control_dir / "postinst"
    postinst_path.write_text(postinst_text, encoding="utf-8")
    os.chmod(postinst_path, 0o755)

    prerm_text = (
        "#!/bin/sh\n"
        "set -e\n"
        "if [ \"$1\" = \"remove\" ] || [ \"$1\" = \"deconfigure\" ]; then\n"
        "    if command -v update-alternatives >/dev/null 2>&1; then\n"
        "        update-alternatives --remove \\\n"
        "            default.plymouth /usr/share/plymouth/themes/banyux-os/banyux-os.plymouth || true\n"
        "    fi\n"
        "fi\n"
        "exit 0\n"
    )
    prerm_path = control_dir / "prerm"
    prerm_path.write_text(prerm_text, encoding="utf-8")
    os.chmod(prerm_path, 0o755)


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
