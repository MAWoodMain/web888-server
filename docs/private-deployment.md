# Private Web-888 deployment checklist

Use this checklist for the stock Web-888 appliance. For custom builds, verify
the OS, service ports and persistence mechanism with the image maintainer.

## Restrict access first

- [ ] Block Internet access **to** the receiver over IPv4 and IPv6. Remove port
  forwards, disable UPnP mapping and turn off the outbound reverse proxy and
  public directory listing. Check the router for remaining mappings.
- [ ] Put the device on an isolated network. Allow SSH (normally TCP 22) only
  from designated management hosts. Allow the web service (normally TCP 8073)
  only from trusted clients. The listener and `/admin` share a port. Anyone
  allowed through that port can reach the login page. Use a VPN for remote
  access and keep the final HTTP hop on a trusted network.
- [ ] Deny device-initiated connections to other private networks by default.
  Allow required DNS, time, updates and explicitly approved integrations.
  Review MQTT, decoder reporting and location sharing before enabling them.

## Update and protect administration

- [ ] Record OS and server versions separately. Before planned downtime check
  active listeners, save logs and securely back up the TF card off-device.
  Have physical access and a spare card available for recovery.
- [ ] Check the [vendor SSH bulletin](https://www.rx-888.com/web/).
  For affected images the vendor requires a manual full **20261106** firmware
  upgrade for CVE-2026-123158. Automatic server updates do not apply this fix.
  Follow the [firmware instructions](https://www.rx-888.com/web/downloads.html)
  and verify the archive against the published SHA-256 before installation.
  Replacing `/root/websdr.bin` alone is temporary on the RAM disk.
- [ ] Set distinct, unique admin and listener passwords. Disable local
  auto-login for both roles, set password-free channels to zero and keep the
  web console local-only. Verify both prompts in a fresh browser session.
  See [Security](https://www.rx-888.com/web/guide/admin/security.html).
- [ ] Change the separate Linux root password with `passwd`. Install a public
  key in `/root/.ssh/authorized_keys` and verify key access in a second session
  before disabling password authentication. On the current stock image, use
  `lbu add /root/.ssh` and `lbu commit -d` to persist reviewed OS changes. Check that key access survives
  reboot and independently verify any changed SSH host fingerprint.
  See [Linux Console](https://www.rx-888.com/web/guide/console.html).

## Verify operation and prepare for recovery

- [ ] Under [Control](https://www.rx-888.com/web/guide/admin/control.html),
  cap external application channels and audio campers. Set nonzero idle and
  daily per-IP limits for remote users. Local clients are exempt. Protect
  critical scheduled jobs by disabling external preemption.
- [ ] After reboot, confirm the expected firmware and server, login prompts,
  network restrictions, audio and waterfall. Review active sessions and router
  logs for unexpected connections. Test recovery on a spare card in isolation.
- [ ] If compromise is suspected, isolate the appliance before routine updates.
  Preserve logs and the original card, rebuild on fresh media from a verified
  patched image, rotate exposed secrets from a trusted machine and restore
  only reviewed settings. Repeat the access checks before reconnecting.
