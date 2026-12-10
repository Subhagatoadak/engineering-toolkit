---
name: release-verification
description: Run independent final delivery gate.
---
# release-verification

Run engkit gate --execute in trusted environment; check exit status and report freshness. List unresolved requirements, findings and checks. Require protected CI before claiming verified delivery.

Use repository policy and report concrete evidence, limitations, and unresolved findings. Do not treat agent claims as evidence or run unreviewed commands.
