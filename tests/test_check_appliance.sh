#!/bin/sh
# Run from the repository root. Mock only local file reads.
set -eu
check() {
    status=0
    output=$(
        cat() { test "$1" = /etc/alpine-release && echo "$release"; }
        awk() {
            test "$2" = /lib/apk/db/installed || exit 1
            printf '%s\n' "$database" | command awk "$1"
        }
        . ./tools/check-appliance.sh
    ) || status=$?
    case "$status:$output" in
        "$1:$2:"*) ;;
        *) echo "Unexpected result: $status $output" >&2; exit 1 ;;
    esac
    case "$output" in *PRIVATE*) exit 1 ;; esac
}

release=3.20.8
database='P:openssh-server-common
V:9.7_p1-r6'
check 2 UNKNOWN
for revision in 0 5 6 7 10 PRIVATE; do
    database="P:openssh-server
V:9.7_p1-r$revision

P:other
V:PRIVATE"
    case "$revision" in
        0|5) check 1 FAIL ;;
        PRIVATE) check 2 UNKNOWN ;;
        *) check 0 PASS ;;
    esac
done
database='P:openssh-server
V:9.7_p1-r6'
release=3.21.0
check 2 UNKNOWN
echo 'Appliance checks passed.'
