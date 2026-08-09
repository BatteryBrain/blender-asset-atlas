"""Deterministic, portable asset identities."""
from __future__ import annotations

import json
import unicodedata
import uuid

IDENTITY_VERSION = "1.0"
_ROOT = uuid.uuid5(uuid.NAMESPACE_DNS, "blender-asset-atlas")
NAMESPACE = uuid.uuid5(_ROOT, f"identity/{IDENTITY_VERSION}")
IDENTITY_FIELDS = (
    "logical_source_id",
    "normalized_source_relative_path",
    "asset_kind",
    "internal_datablock_type",
    "internal_datablock_name",
)


class IdentityPathError(ValueError):
    """A non-source-relative path was supplied for an identity."""


def _nfc(value: object | None) -> str:
    return "" if value is None else unicodedata.normalize("NFC", str(value))


def normalize_relative_path(value: object | None) -> str:
    """Return a case-insensitive, source-relative POSIX path or raise."""
    text = _nfc(value).replace("\\", "/")
    if text.startswith("//"):
        text = text[2:]
    if not text:
        return ""
    if text.startswith("/") or (len(text) > 1 and text[1] == ":"):
        raise IdentityPathError(f"identity path must be source-relative: {value!r}")
    parts: list[str] = []
    for part in text.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            raise IdentityPathError(f"unresolved traversal is not allowed: {value!r}")
        parts.append(part)
    return "/".join(parts).casefold()


def _token(value: object | None) -> str:
    return _nfc(value).strip().casefold()


def canonical_inputs(
    logical_source_id: object, source_relative_path: object, asset_kind: object,
    internal_datablock_type: object, internal_datablock_name: object,
) -> dict[str, str]:
    return {
        "logical_source_id": _token(logical_source_id),
        "normalized_source_relative_path": normalize_relative_path(source_relative_path),
        "asset_kind": _token(asset_kind),
        "internal_datablock_type": _token(internal_datablock_type),
        "internal_datablock_name": _nfc(internal_datablock_name),
    }


def asset_id(
    logical_source_id: object, source_relative_path: object, asset_kind: object,
    internal_datablock_type: object, internal_datablock_name: object,
) -> dict[str, str]:
    """Return identity fields plus a UUIDv5 asset ID."""
    fields = canonical_inputs(logical_source_id, source_relative_path, asset_kind,
                              internal_datablock_type, internal_datablock_name)
    if not fields["logical_source_id"]:
        raise ValueError("logical_source_id is required")
    canonical = json.dumps([fields[name] for name in IDENTITY_FIELDS], ensure_ascii=False,
                           separators=(",", ":"))
    return {
        "atlas_asset_id": str(uuid.uuid5(NAMESPACE, canonical)),
        "identity_version": IDENTITY_VERSION,
        "identity_namespace_uuid": str(NAMESPACE),
        "identity_canonical_string": canonical,
        **fields,
    }

