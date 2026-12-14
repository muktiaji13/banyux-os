# BANYUX OS `0.1.0` (`Nexus`) Installation Guide

## 1. Download & Verify Checksum

Download `banyux-os-0.1.0-amd64.iso` and `banyux-os-0.1.0-amd64.sha256` from:
- https://github.com/muktiaji13/banyux-os/releases/tag/v0.1.0

Verify file integrity before writing it to a USB drive:

```bash
sha256sum -c banyux-os-0.1.0-amd64.sha256
# Expected output:
# banyux-os-0.1.0-amd64.iso: OK
```

## 2. Create Bootable USB Media

### Option A: Ventoy (Recommended)
1. Install Ventoy on a USB drive (`4 GB` minimum, `8 GB+` recommended).
2. Copy `banyux-os-0.1.0-amd64.iso` directly into the Ventoy USB data partition.
3. Boot the target laptop/PC and select `banyux-os-0.1.0-amd64.iso`.

### Option B: Direct Write on Linux (`dd`)
Find your USB device name with `lsblk` (for example `/dev/sdb`, never a partition like `/dev/sdb1`), then write:

```bash
sudo dd if=banyux-os-0.1.0-amd64.iso of=/dev/sdX bs=4M status=progress oflag=sync
```

### Option C: Windows (`Rufus` / `BalenaEtcher`)
- In **BalenaEtcher**: choose `banyux-os-0.1.0-amd64.iso`, select the USB drive, and click **Flash**.
- In **Rufus**: select `banyux-os-0.1.0-amd64.iso`, use **GPT** for UEFI PCs (or **MBR** for older BIOS PCs), and write the image.

## 3. Running in a Virtual Machine (`VirtualBox` or `virt-manager` / KVM)

Recommended VM hardware profile:
- **OS Type:** Linux / Ubuntu (64-bit)
- **CPU:** 2 cores (minimum 1 core)
- **RAM:** `4096 MB` recommended (`2048 MB` minimum)
- **Disk:** `25 GB` dynamic virtual disk (`15 GB` minimum)
- **Graphics:** VMSVGA / Virtio-GPU (`128 MB` video memory, `1280x720` or higher display)
- **Firmware:** Both UEFI (OVMF) and Legacy BIOS are supported.

## 4. Live Session Details

- Booting the ISO enters the Plymouth BANYUX OS splash screen and auto-logs directly into XFCE `4.20` as **`BANYUX Live User`** (`banyux`).
- Live session uses passwordless `sudo` for system setup and testing.
- Default shell in BANYUX Terminal is **Zsh** with BANYUX Blue 2-line prompt, command syntax highlighting (green valid command / `sudo`, red unknown token, underline existing paths), and history autosuggestions.

## 5. Permanent Disk Installation (Calamares)

1. Double-click **`Install BANYUX OS 0.1.0`** on the Desktop (or open from the Application Menu).
2. Choose language, region/timezone (default **Asia/Jakarta**), and keyboard layout.
3. Choose partitioning mode:
   - **Erase disk** (automatic `ext4` + EFI/BIOS bootloader, with optional **LUKS2 encryption**).
   - **Manual partitioning** (for dual-boot: mount EFI System Partition at `/boot/efi` with `boot` flag if UEFI, and root `/` partition as `ext4`/`btrfs`/`xfs`).
4. Enter your real user account details (username, hostname, and password). All new user accounts default to `/usr/bin/zsh`.
5. Wait for Calamares to finish installing and click **Restart Now**.
6. On shutdown, the BANYUX OS Plymouth screen displays the Casper media-eject message (`Press ENTER`). Press **`ENTER`** once to complete rebooting into your newly installed system, then log in using **Slick Greeter**.
