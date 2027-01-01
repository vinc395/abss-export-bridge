# Prepared Git source: 0.2 pilot

Source was extracted and every payload file was SHA-256 checked against the verified portable Windows pilot:

- Release: ABSS-Export-Bridge-0.2-Windows-Pilot.zip
- SHA-256: 5574393f59fbadf6a45585e605a2d490a5d1c7d9b57f96ade41434ce80547236
- Baseline: 46/46 automated tests and 3/3 actual browser suites, independent code review.

The runtime source, launchers, tests and synthetic fixtures remain byte-identical. The historical v0.1 independent review in this Git preparation has one incidental customer-company reference removed to avoid publishing private context. All actual accounting examples are fictional. The portable archive is retained separately; its generated manifest is not checked in, because build_release.py generates a new manifest at package build time. This repository also adds Git-specific privacy, provenance and license-decision documentation.

No Windows runtime or actual ABSS compatibility is implied. Repository visibility and licensing are reserved for the owner.
