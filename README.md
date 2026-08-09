# Blender Asset Atlas

A production pipeline for converting fragmented Blender asset libraries into standardized visual previews, searchable metadata, contact sheets, and QA-verified asset records.

## Problem

Large Blender libraries are often spread across multiple folders and `.blend` files. They are hard to browse consistently and hard to trust: nominally successful renders can still be blank, missing, or disconnected from the asset they were intended to document.

## Approach

`Asset libraries -> Read-only discovery -> Standardized previews -> Searchable metadata -> Visual QA -> Production Atlas`

The pipeline keeps source libraries read-only, gives every discovered asset a deterministic identity, records explicit failures, and reconciles outputs before treating them as evidence. Individual previews are the primary evidence; contact sheets are navigation aids.

## Production case study

One completed Graveyard environment-production run indexed 2,501 identities, validated 2,473 visual previews, produced 256 contact-sheet pages, classified 27 source-content failures, and recorded one intentional nonvisual exclusion. The final reconciliation reported zero unexplained issues. These are production-run results, not software limits.

During QA, IMAGE brush assets with no assigned image could appear to render successfully while producing blank evidence: an unsafe fallback could select unrelated image data. The pipeline rejects that condition and records it as an explicit source-content failure instead.

## What is included

- Read-only Blender `.blend` manifest scanning.
- Config-driven discovery and deterministic identities.
- An isolated Blender preview renderer for objects, collections, and materials.
- Index building, validation, and reconciliation utilities.
- Blender contact-sheet generation.
- Synthetic fixtures and ordinary-Python tests.

No production atlas, source asset inventory, `.blend` file, texture, preview image, Drive mapping, or source-library content is included.

## Quick start

1. Copy `config/example_config.json` to a local file and replace the placeholder paths.
2. Run Blender’s read-only manifest scan for each discovery request:

   ```powershell
   blender --background --factory-startup --python blender/manifest_scan.py -- request.json result.json
   ```

3. Build a discovery plan and manifest:

   ```powershell
   python -m asset_atlas.discovery prepare config/local_config.json work
   python -m asset_atlas.discovery build config/local_config.json work
   ```

4. Render request batches through Blender, then build and reconcile the index:

   ```powershell
   blender --background --factory-startup --python blender/render_assets.py -- render_request.json previews batch_result.json
   python -m asset_atlas.indexing work/asset_manifest.json batch_results atlas_output
   python -m asset_atlas.reconcile atlas_output/reports/atlas_index.json atlas_output
   ```

Commands above are the interfaces implemented in this repository. Rendering requires Blender; discovery, indexing, and reconciliation can be inspected and tested in ordinary Python.

## Limitations

- Preview rendering currently supports objects, collections, and materials; brushes and image decals need their own evidence adapters.
- Material-linked images are reported but never repaired.
- Contact sheets require Blender’s Python environment.
- The pipeline provides standardized technical evidence, not artistic approval or asset suitability decisions.

## Development process

This system was developed as part of the Graveyard environment-production workflow. The artist directed requirements, visual evidence standards, QA criteria, and acceptance; implementation was assisted by coding agents including Codex and Claude Code.

See `docs/` for the implemented pipeline, index schema, and reconciliation behavior. No software license is included because a public license decision has not yet been made.
