# BANYUX OS `0.1.0` (`Nexus`)

**BANYUX OS** is a 64-bit Ubuntu-compatible desktop Linux distribution built with XFCE `4.20`, LightDM Slick Greeter, a Kali-style 2-line BANYUX Blue Zsh terminal (`zsh-syntax-highlighting` + `zsh-autosuggestions`), and the complete suite of native Rust, GTK4, and Chromium CEF BANYUX desktop applications.

- **Edition:** `Banyux OS 0.1.0 (Nexus)` (amd64 / x86_64)
- **Live ISO Size:** `1.92 GiB` (`2,063,349,760` bytes)
- **Boot Support:** Hybrid UEFI (`shim-signed` + `grub-efi-amd64-signed`) and Legacy BIOS (`grub-pc`)
- **Official APT Repo:** `https://muktiaji13.github.io/banyux-apt-repo`

---

# SYSTEM REQUIREMENTS (READ THIS FIRST)

Before downloading or flashing **BANYUX OS 0.1.0**, make sure your PC, laptop, or Virtual Machine meets these requirements:

| Component | Minimum Requirement | Recommended |
|---|---|---|
| Architecture | 64-bit x86_64 (`amd64`) | 64-bit x86_64 multi-core CPU |
| Memory (RAM) | `2 GB` (VM/Live session basic) | `4 GB` or higher (comfortable multitasking & BANYUX Browser) |
| Disk Space | `15 GB` free storage | `25 GB+` SSD/NVMe |
| Boot Mode | Legacy BIOS or UEFI | UEFI (64-bit, Secure Boot compatible via `shim-signed`) |
| Display | `1280x720` resolution | `1920x1080` resolution |
| USB Media | `4 GB` USB flash drive | `8 GB+` USB 3.0 flash drive (or Ventoy USB) |

> **IMPORTANT NOTES:**
> - **Always verify the ISO checksum (`SHA-256` or `MD5`)** after download so corrupted files do not cause failed boots or failed installs.
> - **Wait for the reboot ENTER prompt** at the end of installation: after clicking **Restart Now** in Calamares, Casper ejects the installation media and shows **`Press please remove the installation medium, then press ENTER`** / **`[ Tekan tombol ENTER untuk lanjut Reboot ]`** on the BANYUX splash screen. Press `ENTER` once to finish rebooting into your installed OS.

---

## Download & Checksum Verification (`v0.1.0`)

Download `banyux-os-0.1.0-amd64.iso` (plus `.sha256` and `.md5`) from the GitHub Releases page:

- **Releases Page:** https://github.com/muktiaji13/banyux-os/releases/tag/v0.1.0
- **Filename:** `banyux-os-0.1.0-amd64.iso`
- **Exact Size:** `2,063,349,760` bytes (`1.92 GiB`)
- **SHA-256:** `7aeb4a3ad36d1a02d59aa05abdf0b7d4dc156bcb1d3e0d18f406c39a329e2f3f`
- **MD5:** `e7d10f970cfe00652b0557d829994a42`

Verify your downloaded ISO on Linux before booting or flashing:

```bash
sha256sum -c banyux-os-0.1.0-amd64.sha256
```

---

## Quick Start: Live USB & Virtual Machine

### 1. Boot on Real Hardware (USB Flash Drive)
Use **Ventoy** (recommended: just copy `banyux-os-0.1.0-amd64.iso` onto a Ventoy USB), **Rufus** (Windows, DD/ISO mode), **BalenaEtcher**, or Linux `dd`:

```bash
sudo dd if=banyux-os-0.1.0-amd64.iso of=/dev/sdX bs=4M status=progress oflag=sync
```

### 2. Boot in a Virtual Machine (VirtualBox / `virt-manager`)
- Allocate at least **2 vCPU**, **2048 MB - 4096 MB RAM**, and a **20 GB+ virtual disk**.
- Attach `banyux-os-0.1.0-amd64.iso` as the optical CD/DVD drive and enable UEFI (OVMF) or BIOS boot.

### 3. Live Session & Permanent Install
- Live session automatically logs into desktop as **`BANYUX Live User`** (`banyux`, passwordless `sudo`, default shell `zsh`).
- Double-click **`Install BANYUX OS 0.1.0`** on the desktop to launch the Calamares installer.
- After installation completes and reboot finishes, log in via **Slick Greeter** with the username and password you created.

Full step-by-step instructions: [docs/INSTALLATION.md](docs/INSTALLATION.md).

---

## Included BANYUX Applications

All official BANYUX desktop apps are pre-installed and configured out of the box (plus `build-essential` and `zsh`):

| Package | Version | Role | Source Repo |
|---|---|---|---|
| `banyux-app-hub` | `0.1.4` | BANYUX Software Center & Updater | `muktiaji13/banyux-app-hub` |
| `banyux-browser` | `0.1.2` | Chromium CEF Desktop Browser | `muktiaji13/banyux-browser` |
| `banyux-rust-browser` | `0.1.2` | Lightweight GTK4/WebKitGTK Browser | `muktiaji13/banyux-rust-browser` |
| `banyux-control-center` | `0.2.3` | Unified System Settings UI | `muktiaji13/banyux-control-center` |
| `banyux-files` | `0.1.2` | Native GTK4 Dual-Pane File Manager | `muktiaji13/banyux-file-manager` |
| `banyux-terminal` | `0.1.3` | GPU/CPU Native Terminal Emulator | `muktiaji13/banyux-terminal` |
| `banyux-flow` | `0.1.2` | Visual Automation Workflow Studio | `muktiaji13/banyux-flow` |
| `banyux-quick-action` | `0.1.3` | Fast Launcher (`Alt+Space` / Quick Run) | `muktiaji13/banyux-quick-action` |
| `banyux-desktop-remote` | `0.1.3` | Encrypted Mobile-to-Desktop Remote | `muktiaji13/banyux-desktop-remote` |

---

## Updating BANYUX OS (APT Repo & App Hub)

Users who already installed BANYUX OS **do NOT need to re-download the ISO** to receive updates for BANYUX applications or system packages. Updates are delivered directly over the pre-configured `banyux-apt-repo` (`https://muktiaji13.github.io/banyux-apt-repo`):

- **GUI:** Open **BANYUX App Hub** (`banyux-app-hub`) and check the **Updates** tab.
- **Terminal:**
  ```bash
  sudo apt update && sudo apt upgrade
  ```

See [docs/UPDATES_AND_RELEASES.md](docs/UPDATES_AND_RELEASES.md) for how ISO releases (GitHub Releases / SourceForge) work alongside APT updates.

---

## Repository Structure

```text
banyux-os/
├── .github/workflows/release.yml   # Builds banyux-desktop-base .deb & creates v* GitHub Releases
├── checksums/                      # Official SHA-256 & MD5 checksums for released ISOs
├── configs/                        # Canonical OS identity, Zsh, Plymouth, LightDM & Calamares configs
├── docs/                           # Installation, update architecture, and Cubic build guides
├── packaging/release/              # GitHub Release notes per version tag
└── scripts/
    ├── apply-cubic-chroot.sh       # Applies canonical BANYUX OS config inside a Cubic chroot
    ├── build-desktop-base-deb.py   # Packages banyux-desktop-base_<ver>_all.deb + SHA256SUMS
    ├── upload-iso-release.py       # Streaming ISO verifier & GitHub Release asset uploader
    └── verify-iso.sh               # Checks ISO size (< 2.0 GiB), hybrid MBR signature & hashes
```

---

## Maintainer: Uploading the ISO Asset to GitHub Releases

GitHub Releases allows individual assets up to **`2.0 GiB` (`2,147,483,648` bytes)**, and `banyux-os-0.1.0-amd64.iso` (`2,063,349,760` bytes / `1.92 GiB`) fits under that cap. Because web browser drag-and-drop uploads often time out near 2 GB, use `scripts/upload-iso-release.py` (or `gh release upload`):

```bash
# 1. Dry-run verification (checks < 2.0 GiB cap & matches official SHA-256 / MD5)
python3 scripts/upload-iso-release.py --dry-run --iso ~/Downloads/banyux-os-0.1.0-amd64.iso

# 2. Stream-upload ISO + checksums to GitHub Release v0.1.0
export GITHUB_TOKEN=ghp_your_token_with_contents_write
python3 scripts/upload-iso-release.py --iso ~/Downloads/banyux-os-0.1.0-amd64.iso
```

## License

Original BANYUX OS configuration, scripts, and documentation are licensed under **GPL-3.0-or-later** ([LICENSE](LICENSE)), with upstream third-party Ubuntu, XFCE, Linux kernel, and Calamares package licenses preserved.
