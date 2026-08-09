# QA and reconciliation

A renderer exit code alone is not evidence of a successful asset preview.

The indexer independently checks that every claimed success points to a PNG with a 1024 × 1024 header. The reconciler then verifies:

- every record is terminal;
- asset identities are unique;
- accepted preview paths are unique;
- accepted previews pass the header check;
- failures contain an evidence reason; and
- intentional exclusions contain an exclusion reason.

A failed asset is therefore a first-class final state, not a missing row. This is especially important for source content that cannot produce truthful visual evidence. In the production case study, blank IMAGE-brush evidence caused by a missing assigned image was reclassified as a source-content failure instead of being presented as a successful preview.

The current reconciler does not make aesthetic decisions, repair missing dependencies, or certify third-party licensing. Those remain human QA and source-library responsibilities.

