# BANYUX OS `v0.1.0` (`Nexus`)

First public Live + Installable ISO release of **BANYUX OS (`0.1.0 Nexus`, 64-bit `amd64`)**.

## System Requirements (Minimum / Recommended)

- **CPU:** 64-bit x86_64 (`amd64`)
- **RAM:** `2 GB` minimum (`4 GB+` recommended)
- **Storage:** `15 GB` minimum (`25 GB+` SSD recommended)
- **Firmware:** Hybrid UEFI (`shim-signed` + `grub-efi-amd64-signed`) or Legacy BIOS (`grub-pc`)

## Download & Checksums

- **ISO File:** `banyux-os-0.1.0-amd64.iso` (`2,063,349,760` bytes / `1.92 GiB`)
- **SHA-256:** `7aeb4a3ad36d1a02d59aa05abdf0b7d4dc156bcb1d3e0d18f406c39a329e2f3f`
- **MD5:** `e7d10f970cfe00652b0557d829994a42`

Verify locally before flashing:

```bash
sha256sum -c banyux-os-0.1.0-amd64.sha256
```

## Highlights in `0.1.0 (Nexus)`

- **Clean Live Session (`banyux`):** Passwordless live desktop auto-login via Casper + XFCE `4.20`, zero leaked build users, and one-click `Install BANYUX OS 0.1.0` Calamares launcher.
- **Calamares `3.3.14` Installer:** Full BIOS & UEFI disk partitioning with optional LUKS2 disk encryption, automatic cleanup of live-only configs after installation, and persistent Slick Greeter login screen.
- **Plymouth BANYUX Splash & Reboot Hint:** Keeps the BANYUX OS boot splash and clearly prompts **`[ Tekan tombol ENTER untuk lanjut Reboot ]`** (`label-pango.so` embedded in `initrd`) when Casper ejects installation media after install.
- **Kali-Style BANYUX Blue Zsh Shell:** Default `/usr/bin/zsh` for Live, Root, and installed users with 2-line blue/cyan prompt, `zsh-syntax-highlighting` (green valid commands/`sudo`, red unknown tokens, underlined existing file paths), and `zsh-autosuggestions`.
- **Complete BANYUX App Suite (9/9) + Live Updates:** Pre-installed `banyux-app-hub` (`0.1.4`), `banyux-browser` (`0.1.2`), `banyux-rust-browser` (`0.1.2`), `banyux-control-center` (`0.2.3`), `banyux-files` (`0.1.2`), `banyux-terminal` (`0.1.3`), `banyux-flow` (`0.1.2`), `banyux-quick-action` (`0.1.3`), and `banyux-desktop-remote` (`0.1.3`), wired to `https://muktiaji13.github.io/banyux-apt-repo` for updates without reinstalling the ISO.
- **Clean Hardware Experience:** Silenced `VBoxClient-all` missing-kernel-service popup on QEMU/KVM & bare-metal laptops while keeping VirtualBox Guest Additions functional inside VirtualBox.

## Included Release Assets

- `banyux-os-0.1.0-amd64.iso` (attached from build verification host, `1.92 GiB`)
- `banyux-os-0.1.0-amd64.sha256` & `banyux-os-0.1.0-amd64.md5`
- `banyux-desktop-base_0.1.0_all.deb` (BANYUX OS base shell, Plymouth, and config package)
- `SHA256SUMS`
