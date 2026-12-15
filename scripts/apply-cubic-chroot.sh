#!/usr/bin/env bash
set -euo pipefail

if [ "${EUID}" -ne 0 ]; then
  echo "ERROR: Please run this script as root inside a Cubic or chroot environment." >&2
  exit 1
fi

if [ "$#" -lt 1 ]; then
  echo "Usage: $0 <cubic-custom-root-dir>" >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
ROOT_DIR="$1"
CONFIG_SRC="${REPO_ROOT}/configs"
CHROOT_CONFIGS="${ROOT_DIR}/tmp/banyux-configs"

if [ ! -d "${ROOT_DIR}/etc" ] || [ ! -d "${CONFIG_SRC}" ]; then
  echo "ERROR: Invalid rootfs directory '${ROOT_DIR}' or missing configs '${CONFIG_SRC}'." >&2
  exit 1
fi

echo "=== 1. Staging BANYUX configs and bind mounts into ${ROOT_DIR} ==="
rm -rf "${CHROOT_CONFIGS}"
cp -a "${CONFIG_SRC}" "${CHROOT_CONFIGS}"

ORIG_RESOLV_LINK=""
if [ -L "${ROOT_DIR}/etc/resolv.conf" ]; then
  ORIG_RESOLV_LINK="$(readlink "${ROOT_DIR}/etc/resolv.conf")"
  rm -f "${ROOT_DIR}/etc/resolv.conf"
elif [ -f "${ROOT_DIR}/etc/resolv.conf" ]; then
  cp -a "${ROOT_DIR}/etc/resolv.conf" "${ROOT_DIR}/tmp/resolv.conf.orig"
fi

cat > "${ROOT_DIR}/etc/resolv.conf" <<'EOF'
nameserver 1.1.1.1
nameserver 8.8.8.8
EOF

cat > "${ROOT_DIR}/usr/sbin/policy-rc.d" <<'EOF'
#!/bin/sh
exit 101
EOF
chmod 0755 "${ROOT_DIR}/usr/sbin/policy-rc.d"

cleanup_mounts() {
  for mp in "${ROOT_DIR}/dev/pts" "${ROOT_DIR}/dev" "${ROOT_DIR}/proc" "${ROOT_DIR}/sys"; do
    if mountpoint -q "$mp" 2>/dev/null; then
      umount -lf "$mp" || true
    fi
  done
  rm -f "${ROOT_DIR}/usr/sbin/policy-rc.d"
  rm -rf "${CHROOT_CONFIGS}"
  if [ -n "${ORIG_RESOLV_LINK}" ]; then
    rm -f "${ROOT_DIR}/etc/resolv.conf"
    ln -s "${ORIG_RESOLV_LINK}" "${ROOT_DIR}/etc/resolv.conf"
  elif [ -f "${ROOT_DIR}/tmp/resolv.conf.orig" ]; then
    mv -f "${ROOT_DIR}/tmp/resolv.conf.orig" "${ROOT_DIR}/etc/resolv.conf"
  fi
}
trap cleanup_mounts EXIT

mount --bind /dev "${ROOT_DIR}/dev"
mount --bind /dev/pts "${ROOT_DIR}/dev/pts"
mount -t proc proc "${ROOT_DIR}/proc"
mount -t sysfs sysfs "${ROOT_DIR}/sys"

echo "=== 2. Applying BANYUX OS configuration inside chroot ==="
chroot "${ROOT_DIR}" /bin/bash -euxo pipefail <<'CHROOT_EOF'
export DEBIAN_FRONTEND=noninteractive
export HOME=/root
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

CFG="/tmp/banyux-configs"

echo "--- Removing any leftover UID >= 1000 build users ---"
for u in $(awk -F: '$3 >= 1000 && $3 < 60000 {print $1}' /etc/passwd); do
  userdel -rf "$u" 2>/dev/null || true
done
find / -xdev \( -uid 1000 -o -gid 1000 \) -exec chown -h root:root {} + || true

echo "--- Applying OS identity, Casper config, and MIME associations ---"
install -m 0644 "${CFG}/os-release" /usr/lib/os-release
ln -sf ../usr/lib/os-release /etc/os-release
install -m 0644 "${CFG}/casper.conf" /etc/casper.conf
mkdir -p /etc/skel/.config /etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml
install -m 0644 "${CFG}/mimeapps.list" /etc/skel/.config/mimeapps.list
install -m 0644 "${CFG}/xfce4/xfce4-panel.xml" /etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml
install -m 0644 "${CFG}/xfce4/xfce4-power-manager.xml" /etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-power-manager.xml
if [ -d /etc/xdg/xfce4/panel ]; then
  install -m 0644 "${CFG}/xfce4/xfce4-panel.xml" /etc/xdg/xfce4/panel/default.xml
fi

echo "--- Ensuring panel applets (volume, brightness, battery percentage, Wi-Fi tray) ---"
if command -v apt-get >/dev/null 2>&1; then
  apt-get update
  apt-get install -y --no-install-recommends \
    xfce4-pulseaudio-plugin xfce4-power-manager xfce4-power-manager-plugins \
    network-manager-gnome brightnessctl
fi

echo "--- Applying Plymouth banyux-os theme and label-pango initramfs hook ---"
mkdir -p /usr/share/plymouth/themes/banyux-os /etc/initramfs-tools/hooks
install -m 0644 "${CFG}/plymouth/banyux-os/banyux-os.plymouth" /usr/share/plymouth/themes/banyux-os/banyux-os.plymouth
install -m 0644 "${CFG}/plymouth/banyux-os/splash.script" /usr/share/plymouth/themes/banyux-os/splash.script
install -m 0644 "${CFG}/plymouth/banyux-os/"*.png /usr/share/plymouth/themes/banyux-os/
update-alternatives --install /usr/share/plymouth/themes/default.plymouth default.plymouth /usr/share/plymouth/themes/banyux-os/banyux-os.plymouth 200
update-alternatives --set default.plymouth /usr/share/plymouth/themes/banyux-os/banyux-os.plymouth

cat > /etc/initramfs-tools/hooks/banyux-plymouth-label <<'EOF'
#!/bin/sh
PREREQ="plymouth"
prereqs()
{
    echo "$PREREQ"
}
case $1 in
prereqs)
    prereqs
    exit 0
    ;;
esac

. /usr/share/initramfs-tools/hook-functions

if [ ! -e "${DESTDIR}/usr/lib/x86_64-linux-gnu/plymouth/label-pango.so" ] && [ -f /usr/lib/x86_64-linux-gnu/plymouth/label-pango.so ]; then
    copy_exec /usr/lib/x86_64-linux-gnu/plymouth/label-pango.so /usr/lib/x86_64-linux-gnu/plymouth/
fi
EOF
chmod 0755 /etc/initramfs-tools/hooks/banyux-plymouth-label

echo "--- Locking LightDM greeter to slick-greeter and configuring nopasswdlogin ---"
if [ -f /usr/share/xgreeters/slick-greeter.desktop ]; then
  update-alternatives --install /usr/share/xgreeters/lightdm-greeter.desktop lightdm-greeter /usr/share/xgreeters/slick-greeter.desktop 80
  update-alternatives --set lightdm-greeter /usr/share/xgreeters/slick-greeter.desktop
fi
mkdir -p /etc/lightdm/lightdm.conf.d
install -m 0644 "${CFG}/lightdm/60-banyux-session.conf" /etc/lightdm/lightdm.conf.d/60-banyux-session.conf
install -m 0644 "${CFG}/lightdm/80-slick-greeter.conf" /etc/lightdm/lightdm.conf.d/80-slick-greeter.conf

groupadd -r nopasswdlogin 2>/dev/null || true
if [ -f /etc/pam.d/lightdm ] && ! grep -q 'pam_succeed_if.so user ingroup nopasswdlogin' /etc/pam.d/lightdm; then
  sed -i '/^@include common-auth$/i auth      sufficient pam_succeed_if.so user ingroup nopasswdlogin' /etc/pam.d/lightdm
fi

echo "--- Silencing VirtualBox VBoxClient missing-kernel-service popup on QEMU/bare-metal ---"
if [ -f /usr/bin/VBoxClient-all ]; then
  sed -i -E 's|^[[:space:]]*notify-send .*VBoxClient.*$|    :|g' /usr/bin/VBoxClient-all
fi

echo "--- Configuring Kali-style Zsh defaults ---"
if [ -x /usr/bin/zsh ]; then
  [ -f /etc/default/useradd ] && sed -i 's|^#\?SHELL=.*|SHELL=/usr/bin/zsh|' /etc/default/useradd
  [ -f /etc/adduser.conf ] && sed -i 's|^#\?DSHELL=.*|DSHELL=/usr/bin/zsh|' /etc/adduser.conf
  chsh -s /usr/bin/zsh root || usermod -s /usr/bin/zsh root
fi
install -m 0644 "${CFG}/zsh/zshrc" /etc/skel/.zshrc
install -m 0644 "${CFG}/zsh/zshrc" /root/.zshrc

echo "--- Applying Calamares modules ---"
if [ -d /etc/calamares ]; then
  mkdir -p /etc/calamares/modules
  install -m 0644 "${CFG}/calamares/settings.conf" /etc/calamares/settings.conf
  install -m 0644 "${CFG}/calamares/modules/"*.conf /etc/calamares/modules/
fi

echo "--- Configuring Casper 15autologin & 25adduser ---"
mkdir -p /usr/share/initramfs-tools/scripts/casper-bottom
cat > /usr/share/initramfs-tools/scripts/casper-bottom/15autologin <<'EOF'
#!/bin/sh

PREREQ=""
DESCRIPTION="Setting up automatic login..."

prereqs()
{
       echo "$PREREQ"
}

case $1 in
prereqs)
       prereqs
       exit 0
       ;;
esac

. /scripts/casper-functions

log_begin_msg "$DESCRIPTION"

if [ -d /root/etc/lightdm ]; then
    mkdir -p /root/etc/lightdm/lightdm.conf.d
    cat > /root/etc/lightdm/lightdm.conf.d/99-casper-live-autologin.conf <<LIGHTDM_EOF
[Seat:*]
allow-guest=false
autologin-guest=false
autologin-user=$USERNAME
autologin-user-timeout=0
autologin-session=xfce
user-session=xfce
LIGHTDM_EOF
    chmod 644 /root/etc/lightdm/lightdm.conf.d/99-casper-live-autologin.conf
fi

log_end_msg
EOF
chmod 0755 /usr/share/initramfs-tools/scripts/casper-bottom/15autologin

cat > /usr/share/initramfs-tools/scripts/casper-bottom/25adduser <<'EOF'
#!/bin/sh

PREREQ=""
DESCRIPTION="Adding live session user..."

prereqs()
{
       echo "$PREREQ"
}

case $1 in
prereqs)
       prereqs
       exit 0
       ;;
esac

. /scripts/casper-functions
load_confmodule

log_begin_msg "$DESCRIPTION"

db_set passwd/root-password-crypted '*'
db_set passwd/user-password-crypted U6aMy0wojraho
db_set passwd/user-fullname "$USERFULLNAME"
db_set passwd/username "$USERNAME"
db_set passwd/user-uid 1000
db_set passwd/make-user true

if [ -x /root/usr/lib/user-setup/user-setup-apply ]; then
    chroot /root /usr/lib/user-setup/user-setup-apply >/dev/null 2>&1 || true
fi

if ! chroot /root id -u "$USERNAME" >/dev/null 2>&1; then
    chroot /root useradd -m -u 1000 -s /usr/bin/zsh -c "$USERFULLNAME" "$USERNAME" || true
fi

if [ -x /root/usr/bin/zsh ]; then
    chroot /root usermod -s /usr/bin/zsh "$USERNAME" >/dev/null 2>&1 || true
fi

if [ ! -f "/root/home/$USERNAME/.zshrc" ] && [ -f /root/etc/skel/.zshrc ]; then
    cp -f /root/etc/skel/.zshrc "/root/home/$USERNAME/.zshrc" || true
fi

for grp in adm cdrom sudo dip plugdev lpadmin nopasswdlogin; do
    if chroot /root getent group "$grp" >/dev/null 2>&1; then
        chroot /root usermod -aG "$grp" "$USERNAME" >/dev/null 2>&1 || true
    fi
done

chroot /root passwd -d "$USERNAME" >/dev/null 2>&1 || true

if [ -d /root/etc/sudoers.d ]; then
    echo "${USERNAME} ALL=(ALL) NOPASSWD: ALL" > /root/etc/sudoers.d/casper
    chmod 0440 /root/etc/sudoers.d/casper
fi

mkdir -p "/root/home/$USERNAME/Desktop"
if [ -f /root/etc/skel/Desktop/install-banyux-os.desktop ]; then
    cp -f /root/etc/skel/Desktop/install-banyux-os.desktop "/root/home/$USERNAME/Desktop/install-banyux-os.desktop"
    chmod 0755 "/root/home/$USERNAME/Desktop/install-banyux-os.desktop"
fi

chroot /root chown -R "$USERNAME:$USERNAME" "/home/$USERNAME"
log_end_msg
EOF
chmod 0755 /usr/share/initramfs-tools/scripts/casper-bottom/25adduser

echo "--- Rebuilding XZ initramfs and verifying UID 1000 cleanliness ---"
update-initramfs -c -k all 2>/dev/null || update-initramfs -u -k all
BAD_USERS=$(awk -F: '$3 >= 1000 && $3 < 60000 {print}' /etc/passwd)
if [ -n "$BAD_USERS" ]; then
  echo "ERROR: Unexpected human user in /etc/passwd: $BAD_USERS" >&2
  exit 1
fi
UID1000_LEFT=$(find / -xdev \( -uid 1000 -o -gid 1000 \) | wc -l)
if [ "$UID1000_LEFT" -ne 0 ]; then
  echo "ERROR: Leftover UID/GID 1000 files: $UID1000_LEFT" >&2
  exit 1
fi

rm -rf /tmp/* /var/tmp/* /var/cache/apt/archives/*.deb /root/.cache
find /var/log -type f -exec truncate -s 0 {} + 2>/dev/null || true
: > /etc/machine-id
CHROOT_EOF

echo "Chroot customization complete for ${ROOT_DIR}."
