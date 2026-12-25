# Changelog

One version number covers the whole repository: the release tag, `version` in `CITATION.cff` and `info.version` in
`openapi.json` and `openapi.yaml` are the same. `scripts/build.py` reads the number from `CITATION.cff` when it writes
the OpenAPI description, so they cannot drift apart.

## 1.0.1 (2026-12-25)

- `data/dubai-property-rules.json` rebuilt from dubai-property-rules 1.0.4: the source of the Golden Visa rule is the
  GDRFA page, with the archived Dubai Land Department page next to it. The archive of 1.0.0 holds the earlier file.
- `info.version` of the OpenAPI description is now 1.0.1. In release 1.0.0 it read 1.1.0, a number left from a draft
  that was never released. The paths and schemas are the same as in 1.0.0: only the number and the wording of
  `info.description` changed.
- The company line in the description, the page and the Zenodo record text follows the current wording.

## 1.0.0 (2026-12-25)

- First release: five JSON files, `openapi.json`, `openapi.yaml`, the page and the checks.
