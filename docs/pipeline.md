# Pipeline architecture

The pipeline is deliberately split into stages with small, durable JSON boundaries.

1. **Read-only discovery** uses "blender/manifest_scan.py", which calls Blender's library loader rather than opening a source file as the active scene. It writes only the result JSON specified on the command line.
2. **Planning and identity** uses "asset_atlas.discovery". The supplied configuration determines source roots and profiles; every record receives a UUIDv5 identity derived only from logical source ID, source-relative path, asset kind, datablock type, and datablock name.
3. **Preview evidence** uses "blender/render_assets.py" in a factory-startup background Blender process. It appends the requested target into an isolated scene, applies a neutral two-light rig, frames the evaluated bounds, and writes a 1024px PNG. It does not save a ".blend" or write source files.
4. **Indexing** merges the manifest and renderer batch results. A success is downgraded to failure if its declared preview is absent or not 1024px.
5. **Reconciliation** rejects pending records, duplicate identities or accepted preview paths, malformed success images, failures without evidence, and exclusions without reasons.
6. **Contact sheets** are generated only after index output. They are navigation pages with tile-map JSON sidecars; individual previews remain the visual evidence.

Implemented: the stages above for manifest-scanned objects, collections, and materials. Image decals, brushes, and bespoke presentation corrections are intentionally left as adapters rather than silently represented by a generic render.

Optional: "blender/contact_sheets.py" requires Blender Python but no source-library access.

Production-specific work such as cloud publication mappings, recovery queues, source migrations, and incident-specific repair scripts is intentionally not part of this repository.

