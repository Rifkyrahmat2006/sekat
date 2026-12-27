"""Sandi dan tautan VLESS disimpan di brankas kata sandi GNOME (libsecret)."""
import gi

gi.require_version("Secret", "1")
from gi.repository import GLib, Secret  # noqa: E402

from .core import SekatError  # noqa: E402

SCHEMA = Secret.Schema.new("local.sekat.Sekat", Secret.SchemaFlags.NONE,
                           {"profile": Secret.SchemaAttributeType.STRING})


def get(profile_id):
    try:
        return Secret.password_lookup_sync(SCHEMA, {"profile": profile_id}, None) or ""
    except GLib.Error:
        raise SekatError("Brankas kata sandi GNOME tidak bisa dibuka.") from None


def put(profile_id, name, value):
    try:
        if value:
            Secret.password_store_sync(SCHEMA, {"profile": profile_id}, Secret.COLLECTION_DEFAULT,
                                       f"Sekat: {name}", value, None)
        else:
            Secret.password_clear_sync(SCHEMA, {"profile": profile_id}, None)
    except GLib.Error:
        raise SekatError("Brankas kata sandi GNOME tidak bisa dibuka.") from None
