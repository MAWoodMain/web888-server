# Web-888 Web Server Code

This code is forked from KiwiSDR project.

## The notable changes:

1. Use Linux Kernel Driver to interactive with hardware. No strict timing requirement on code.
1. Use Linux Pthread scheduler to replace userland task scheduler. Add lock protection in many code paths, which was assumed running in single core.
1. Use native thread instead of process for most blocking opertaions.
1. Use hardware GPS instead of Software Defined GPS receiver
1. Use PPS signal to tune ADC clock.
1. Disable ToDA extention for now
1. Use CMake as build system instead of Makefile, gcc as compiler instead of clang.

## Private installations

Read the [deployment checklist](docs/private-deployment.md) before connecting
the device. On the appliance, run `sh tools/check-appliance.sh` from a trusted
copy. Exit 0 means the installed Alpine 3.20 package meets the SSH advisory
minimum, 1 means older and 2 means unknown. Confirm the running daemon and
persistent firmware separately. Server builds cannot patch OpenSSH.

Set and verify distinct, strong administrator and listener passwords in the
UI first. Keep a recovery path. On a trusted computer, put offline copies of
`admin.json` and `websdr.json` in a private POSIX directory outside the checkout.
For encrypted placeholders use the UI instead.

```sh
python3 tools/private_config.py /path/to/private-copy
# After reviewing the preview
python3 tools/private_config.py /path/to/private-copy --apply
```

This turns off both local auto-logins, anonymous channels, registration,
automatic NAT requests and dynamic DNS startup. It selects Domain Name,
restricts the console to local access and removes the MQTT broker setting.
MQTT credentials are retained. Disable independent proxy services, existing
port forwards and unwanted decoder reports separately.

Keep the backup directory private. Each file is replaced atomically. Restore
both originals after any interruption. Only transfer the two reviewed JSON
files to the stopped receiver. Verify settings and access after reboot.

## Build for ARMv7 with QEMU

Use a workspace on a filesystem allowing execution and device nodes (set
`TMPDIR` accordingly). Use a disposable Debian builder with ARM binfmt support enabled. A chroot
shares the host kernel. Keep production secrets and unrelated source trees
off the builder. The setup script retains Alpine 3.21 for compatibility with
the existing toolchain. That branch has [on-request support only](https://alpinelinux.org/releases/).
Check the target's shared libraries before deploying a build.

Start at the root of a clean checkout of the revision you intend to build.
Review `tools/setup.sh` and the submodule URLs before running these commands.
The setup script checks the ARMv7 minirootfs against a pinned SHA-256 digest
before extraction. Stop if verification fails. To refresh the pin, verify the
new archive against its detached signature and the release signing key
published on [Alpine Downloads](https://alpinelinux.org/downloads/) first.

```sh
set -eu
sudo apt install qemu-user-static binfmt-support curl ca-certificates tar coreutils file
git submodule update --init --recursive
git rev-parse HEAD
git submodule status --recursive
src=$PWD
workspace=$(mktemp -d)
git ls-files --recurse-submodules -z > "$workspace/files"
tar -cf "$workspace/source.tar" --null -T "$workspace/files"
cd "$workspace"
sudo sh "$src/tools/setup.sh"
```

Build as an unprivileged user inside the new chroot. Copy only tracked files
so the build does not need a Git credential or a writable host checkout.
The default EiBi station schedule is the bundled snapshot and may be stale.
Pass `-DEIBI_SCHEDULE=/path/to/reviewed.csv` to CMake for a trusted local
replacement. Some external dependencies still need network access.

```sh
sudo chroot alpine-root /bin/sh -ec 'adduser -D builder'
sudo chroot --userspec=builder:builder alpine-root /bin/sh -ec '
    export HOME=/home/builder
    cd "$HOME"
    tar -xf -
    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
    cmake --build build --parallel
' < source.tar
sudo file alpine-root/home/builder/build/websdr.bin
sudo sha256sum alpine-root/home/builder/build/websdr.bin
```

Confirm a 32-bit ARM EABI5 binary with interpreter `/lib/ld-musl-armhf.so.1`.
Keep the binary hash and source revisions with your build records.
Test on matching Zynq hardware before replacing `websdr.bin` on the TF card.
Replacing the server alone does not update the operating system or SSH.

When `ENABLE_ACARS=ON`, also install `build/acarsdec` as
`/media/mmcblk0p1/acarsdec` and make it executable. The server feeds this
audio-only decoder raw 12 kHz mono PCM. The bundled frontend links directly
to the acarsdec decoder core and does not require SDR or audio-file libraries.
The AIS decoder is built into `websdr.bin`; no separate AIS executable is
installed. The extension receives one selected NFM channel:
AIS 1 at 161.975 MHz or AIS 2 at 162.025 MHz.

## Native browser harness

The native harness builds the server for the current Linux host, replaces the
Zynq hardware interface with deterministic fake receiver and waterfall data,
and opens the UI in headless Chromium.

Install the browser test dependency and Chromium once:

```sh
npm ci
npx playwright install chromium
```

Run the complete build and browser smoke test:

```sh
npm run test:native-browser
```

The native build runs its CTest regressions before opening Chromium. These
include a dependency-free JavaScript MQTT broker that verifies the server's
credentials, client ID, topics, QoS, and JSON payloads for startup and status
publications. Run all JavaScript and native browser regressions with:

```sh
npm run test:regression
```

GitHub Actions runs two verification jobs on every push and pull request. One
runs the native host regressions, while a separate job performs a non-harness
Release build that compiles and links the production Zynq source path. The
latter is still an x86 compile check and does not replace validation on Zynq
hardware.

Set `WEBSDR_HARNESS_PORT` to use a port other than 8073. The native harness
does not start GPS, update, registration, LED, or other target-only services.
DRM is excluded because its decoder processes depend on the target FDK-AAC
runtime.

## Modern web UI

The browser UI uses a compatibility-first design system layered over the
existing `w3_*` helpers. The implementation is intentionally framework-free so
the receiver, admin interface, and extensions keep their existing callback,
WebSocket, canvas, and embedded-asset behavior.

- `web/kiwi/modern_ui.css` defines semantic design tokens and the shared
  receiver, admin, extension, control, focus, and responsive styles.
- `web/kiwi/modern_ui.js` applies and persists the selected color theme.
- `web/kiwi/w3_util.js` emits stable `ui-*` component hooks while retaining the
  legacy W3.CSS classes used by existing callers and external extensions.
- `web/web.cpp` and `CMakeLists.txt` must both include any new UI asset so
  development loading and release embedding stay consistent.

The built-in modern themes are **Midnight** (default), **Ember**, and
**Cloud**. **Classic** retains the legacy layout and palette.
They override semantic tokens through `data-ui-theme` on the document root.
Each uses neutral surfaces, one primary accent, and semantic status colors
instead of the legacy per-control rainbow palette. New themes should change
tokens instead of adding theme-specific component markup. Spectrum and
waterfall colormaps remain independent from the application theme.

When changing the UI:

1. Preserve existing element IDs, callback signatures, panel metadata, and
   canvas sizing behavior.
2. Prefer shared `ui-*` hooks or semantic tokens over page-specific color
   overrides.
3. Keep keyboard focus visible and respect `prefers-reduced-motion`.
4. Run `npm run test:native-browser`. The smoke test checks all themes plus
   desktop, tablet, phone portrait, and phone landscape receiver layouts, and
   desktop/tablet/phone admin layouts.
