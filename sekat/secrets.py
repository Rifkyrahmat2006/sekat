"""Sandi dan tautan VLESS: libsecret (brankas GNOME) di Linux, DPAPI di Windows."""
import sys

from .errors import SekatError
from .platform import VAULT

LOCKED = f"{VAULT[0].upper()}{VAULT[1:]} tidak bisa dibuka."

if sys.platform == "win32":
    from .platform import secret_get, secret_put

    def get(profile_id):
        try:
            return secret_get(profile_id)
        except (OSError, ValueError):
            raise SekatError(LOCKED) from None

    def put(profile_id, name, value):
        try:
            secret_put(profile_id, value)
        except OSError:
            raise SekatError(LOCKED) from None
else:
    import gi

    gi.require_version("Secret", "1")
    from gi.repository import GLib, Secret

    SCHEMA = Secret.Schema.new("local.sekat.Sekat", Secret.SchemaFlags.NONE,
                               {"profile": Secret.SchemaAttributeType.STRING})

    def get(profile_id):
        try:
            return Secret.password_lookup_sync(SCHEMA, {"profile": profile_id}, None) or ""
        except GLib.Error:
            raise SekatError(LOCKED) from None

    def put(profile_id, name, value):
        try:
            if value:
                Secret.password_store_sync(SCHEMA, {"profile": profile_id},
                                           Secret.COLLECTION_DEFAULT, f"Sekat: {name}", value, None)
            else:
                Secret.password_clear_sync(SCHEMA, {"profile": profile_id}, None)
        except GLib.Error:
            raise SekatError(LOCKED) from None
