#!/usr/bin/env python3
"""Prepare a private Web-888 configuration on a trusted offline POSIX copy.

Set and verify distinct admin and listener passwords first. Copy only the
updated JSON files back while offline. Keep backups private. Independently
disable proxy services and remove existing router mappings.
"""

import argparse
import json
import os
from pathlib import Path
import stat
import tempfile


# Security, Public, Network and Connect settings in web/kiwi/admin*.js.
PROFILE = {
    "admin.json": {
        "admin_auto_login": False,
        "user_auto_login": False,
        "console_local": True,
        "kiwisdr_com_register": False,
        "sdr_hu_register": False,
        "auto_add_nat": False,
        "duc_enable": False,
    },
    "websdr.json": {
        "chan_no_pwd": 0,
        "sdr_hu_dom_sel": 0,  # Domain Name, not Reverse Proxy
    },
}


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def write_private(path, data):
    with open(path, "xb", opener=opener_private) as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def opener_private(path, flags):
    return os.open(path, flags, 0o600)


def apply_profile(directory, originals, updates):
    backup = Path(tempfile.mkdtemp(prefix="backup-", dir=directory))
    if backup.stat().st_mode & 0o077:
        raise OSError
    for name, data in originals.items():
        write_private(backup / name, data)
    print("Originals saved in", backup.name)
    with tempfile.TemporaryDirectory(dir=directory) as stage:
        for name, data in updates.items():
            write_private(Path(stage) / name, data)
        # Atomic per file only. Restore both originals after an interruption.
        for name in updates:
            os.replace(Path(stage) / name, directory / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--apply", action="store_true", help="back up and replace changed files")
    args = parser.parse_args()
    originals = {}
    updates = {}
    try:
        if args.directory.is_symlink():
            raise ValueError
        for name, settings in PROFILE.items():
            path = args.directory / name
            if not stat.S_ISREG(path.lstat().st_mode):
                raise ValueError
            originals[name] = path.read_bytes()
            config = json.loads(originals[name].decode("utf-8"), object_pairs_hook=unique_object)
            if not isinstance(config, dict):
                raise ValueError
            if name == "admin.json":
                passwords = [config.get(key) for key in ("admin_password", "user_password")]
                if any(not isinstance(p, str) or not p.strip() or p.strip().lower() in {"(encrypted)", "changeme"}
                       for p in passwords) or passwords[0] == passwords[1]:
                    parser.error("Set and verify distinct non-default passwords first. "
                                 "For encrypted placeholders use the admin UI instead.")
            changed = [key for key, target in settings.items()
                       if type(config.get(key)) is not type(target) or config[key] != target]
            # net/mqttpub.cpp skips publishing when the broker key is absent.
            if name == "admin.json" and "mqtt_server" in config:
                del config["mqtt_server"]
                changed.append("mqtt_server")
            config.update(settings)
            data = json.dumps(config, ensure_ascii=False, allow_nan=False, indent=2)
            if changed:
                print(name, ", ".join(changed))
                updates[name] = (data + "\n").encode("utf-8")
    except (ValueError, OSError, RecursionError):
        parser.error("Expected regular UTF-8 JSON object files with unique keys.")
    print("Separately disable reverse proxy services and remove router mappings.")
    if not updates:
        print("No changes needed.")
    elif not args.apply:
        print("Dry run. Use --apply to write changes.")
    else:
        try:
            apply_profile(args.directory, originals, updates)
        except OSError:
            parser.error("Write failed. Restore both originals before using the copy.")
        print("Updated offline copy.")


if __name__ == "__main__":
    main()
