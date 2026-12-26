#!/bin/sh
set -eu

# Bootstrap apk, its repository signing keys and TLS roots together. Check
# Alpine's published .sha256 for this exact ARMv7 release when updating.
release=https://dl-cdn.alpinelinux.org/alpine/v3.21
archive=alpine-minirootfs-3.21.10-armv7.tar.gz
digest=ec4f55df5f302ddcb92ebeae5d72f5a9155c2c0046e5b1136e9be2f7005128fe
alpine_url=${alpine_url:-$release}
case "$alpine_url" in
    https://*) ;;
    *) echo 'alpine_url must use HTTPS' >&2; exit 1 ;;
esac
case "$alpine_url" in
    *[[:space:]]*) echo 'Expected a single repository URL' >&2; exit 1 ;;
esac

if [ -e alpine-root ] || [ -L alpine-root ]; then
    echo 'Use a fresh directory. Refusing to overwrite alpine-root.' >&2
    exit 1
fi

# Keep incomplete installations private and never extract over a previous
# chroot, which could contain host bind mounts or stale trust settings.
stage=$(mktemp -d ./alpine-setup.XXXXXXXX)
trap 'rm -rf -- "$stage"' EXIT
root_dir=$stage/root
mkdir "$root_dir"
curl -q --fail --location --proto '=https' --proto-redir '=https' \
    "$release/releases/armv7/$archive" -o "$stage/$archive"
printf '%s  %s\n' "$digest" "$stage/$archive" | sha256sum -c -
tar -xzf "$stage/$archive" -C "$root_dir"
mknod -m 666 "$root_dir/dev/null" c 1 3
cp /usr/bin/qemu-arm-static "$root_dir/usr/bin/"
cp /etc/resolv.conf "$root_dir/etc/"
printf '%s/main\n%s/community\n' "$alpine_url" "$alpine_url" > "$root_dir/etc/apk/repositories"

chroot "$root_dir" /bin/sh -e <<'EOF_CHROOT'
apk update
apk upgrade
apk add alpine-base bash openssh-server wpa_supplicant git dhcpcd dnsmasq \
    u-boot-tools hostapd iptables avahi dbus chrony gpsd curl-dev htop frp jq \
    libunwind zlib noip2 noip2-openrc netpbm musl-dev linux-headers g++ gcc \
    cmake make minify fftw-dev fdk-aac-dev pkgconf perl gpsd-dev libunwind-dev \
    zlib-dev sqlite-dev sqlite-static libconfig-static libconfig-dev patch \
    automake autoconf
EOF_CHROOT

mv -T "$root_dir" alpine-root
