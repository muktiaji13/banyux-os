# Cubic Remastering & Reproducible ISO Build Guide

`banyux-os-0.1.0-amd64.iso` is built on Ubuntu `26.04` (`resolute`, 64-bit) using **Cubic** (`custom-root` + `custom-disk`), **Casper** live boot, and **Calamares** disk installer.

## 1. Preparing `custom-root` in Cubic

1. Open Cubic and create or open a project directory (e.g. `~/ISO/cubic-banyux`).
2. Inside the build environment, ensure all 9 official BANYUX packages from `banyux-apt-repo` are installed alongside XFCE `4.20`, LightDM + `slick-greeter`, `calamares`, `casper`, `grub-pc-bin`, `grub-efi-amd64-signed`, `shim-signed`, `zsh`, `zsh-autosuggestions`, `zsh-syntax-highlighting`, and `plymouth-label`.
3. Purge `ibus-gtk3` and `ibus-gtk4` if unneeded so GTK/CEF text fields use native XKB input cleanly without stale IBus socket lockups.

## 2. Applying Canonical BANYUX OS Configs

From the root of a clone of this repo (`sudo` required for chroot bind mounts and `update-initramfs`):

```bash
sudo ./scripts/apply-cubic-chroot.sh /path/to/cubic-project/custom-root
```

What [`scripts/apply-cubic-chroot.sh`](../scripts/apply-cubic-chroot.sh) configures and validates:
- Removes any leftover `UID 1000..59999` human accounts and resets stray `UID/GID 1000` files to `root:root` so Casper can create a clean `banyux` Live user cleanly on boot.
- Installs `/etc/os-release`, `/etc/casper.conf`, and default MIME handlers (`org.banyux.Browser.desktop`, `org.banyux.FileManager.desktop`).
- Configures Plymouth `banyux-os` theme (`splash.script`) plus `/etc/initramfs-tools/hooks/banyux-plymouth-label` (`label-pango.so`) so media-eject `ENTER` prompts render clearly over the splash screen instead of appearing hung.
- Locks `lightdm-greeter` to `/usr/share/xgreeters/slick-greeter.desktop` via `update-alternatives` and `80-slick-greeter.conf`, ensuring installed systems keep the Slick Greeter login look.
- Patches `/usr/bin/VBoxClient-all` to suppress missing-kernel-service `notify-send` popups on QEMU/KVM and bare-metal hardware while keeping VirtualBox Guest Additions working inside VirtualBox.
- Configures Kali-style 2-line BANYUX Blue Zsh (`/etc/skel/.zshrc`, `/root/.zshrc`, `SHELL=/usr/bin/zsh`).
- Configures Calamares modules (`settings.conf`, `welcome.conf`, `partition.conf`, `users.conf`, `initramfs.conf`, `shellprocess_rmcdrom.conf`).
- Configures Casper `15autologin` (writing `[Seat:*]` `99-casper-live-autologin.conf` into the live overlay) and `25adduser` (`nopasswdlogin` + Zsh + desktop installer shortcut), then rebuilds XZ-compressed `initramfs`.

## 3. Syncing Kernel/Initrd & Packing Hybrid ISO

1. Copy `<custom-root>/boot/vmlinuz-*` and `<custom-root>/boot/initrd.img-*` to `<custom-disk>/casper/vmlinuz` and `<custom-disk>/casper/initrd`.
2. Regenerate `<custom-disk>/casper/filesystem.manifest` and `<custom-disk>/casper/filesystem.manifest-remove` (`calamares`, `calamares-settings-*`, `casper`, `lupin-casper`).
3. Compress `<custom-root>` to `<custom-disk>/casper/filesystem.squashfs` with XZ (`-b 1M -Xdict-size 100% -Xbcj x86`).
4. Pack the hybrid UEFI + Legacy BIOS ISO with `xorriso` and verify:

```bash
./scripts/verify-iso.sh /path/to/banyux-os-0.1.0-amd64.iso
```
