#!/bin/sh
# Local installed-package check only. No daemon, account or network inspection.
# https://alpinelinux.org/posts/2026-11-05-openssh-password-authentication-bypass/
set -u

unknown() {
    echo "UNKNOWN: $1"
    exit 2
}

release=$(cat /etc/alpine-release 2>/dev/null) || unknown 'Cannot read Alpine release.'
case "$release" in
    3.20|3.20.*) ;;
    *) unknown 'Only stock Alpine 3.20 is covered.' ;;
esac

# Read the local apk v2 database without contacting any repositories.
version=$(awk '
    /^P:/ { server = ($0 == "P:openssh-server") }
    /^V:/ && server { print substr($0, 3) }
' /lib/apk/db/installed 2>/dev/null) || unknown 'Cannot read installed package database.'

# Avoid applying the 3.20 backport threshold to a different package series.
case "$version" in
    9.7_p1-r[0-5])
        echo 'FAIL: openssh-server predates 9.7_p1-r6. Restrict SSH and install the fixed full Web-888 image.'
        exit 1 ;;
    9.7_p1-r[6-9]|9.7_p1-r[1-9][0-9])
        echo 'PASS: installed openssh-server meets the Alpine 3.20 SSH advisory minimum.'
        echo 'Confirm reboot after updating. Running daemon and persistent firmware are unverified.' ;;
    *) unknown 'openssh-server missing or outside recognised 9.7_p1 revisions.' ;;
esac
