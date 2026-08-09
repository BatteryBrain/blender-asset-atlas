# Metadata and index schema

"asset_manifest.json" is an internal runtime artifact. It may contain absolute source paths so that Blender can read the local source library; it must not be committed or published.

The public-facing index shape is written to "reports/atlas_index.json" and contains:

| Field | Meaning |
| --- | --- |
| "atlas_asset_id" | Stable UUIDv5 identity for an asset. |
| "asset_name", "asset_type", "source" | Human-readable discovery fields. |
| "relative_source_path" | Source-relative path only; no workstation root is emitted. |
| "preview_path" | Relative output path for a validated preview, or null. |
| "preview_method" | Rendering or evidence method requested/recorded. |
| "result" | "SUCCESS", "FAILED", "EXCLUDED", or "PENDING". |
| "final_disposition" | Explicit summary of the result state. |
| "warnings", "failure_reason", "exclusion_reason" | Evidence and exception context. |
| "render_seconds" | Renderer-observed duration, when available. |

The identity contract uses NFC Unicode normalization, a normalized source-relative path, controlled-vocabulary token casefolding, and compact JSON serialization. It does not depend on absolute path, output location, catalog assignment, timestamp, or record order.

