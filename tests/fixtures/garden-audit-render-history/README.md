# garden-audit-render history

Frozen copies of `tomo/scripts/garden-audit-render.py` at three commits of squash-merged feature branches. A clone of
the repository does not hold those commits, so the byte-identity tests read these files through
`tests/garden_audit_render_history.py` instead of `git show`.

| File | Commit | Blob | Used by |
|---|---|---|---|
| `garden-audit-render.8d866bb.py.txt` | `8d866bb` (last commit before spec 033 Phase 1) | `d75baa8cea3b720a2dfe4125e30b46bc2434a19b` | `tests/test_garden_audit_render_con3_byte_identity.py` (CON-3) |
| `garden-audit-render.24d46d2.py.txt` | `24d46d278a50b88f5b7aaaddc2c39e9e8ecd87d7` | `b4dc9bbbdb0dd453d3e4dc1ef99cf04d446587f5` | `test_inline_resident_report_unaffected_findings_byte_identical_con7` |
| `garden-audit-render.68c4594.py.txt` | `68c4594` (before the spec 032 Summary-line fix) | `986df229c070d57056b35555af7775518be11e54` | `test_mixed_doc_body_resident_output_byte_identical_con7` |

Each file was fetched from GitHub (`contents/tomo/scripts/garden-audit-render.py?ref=<commit>`) on 2026-12-15 and
checked with `git hash-object` against the blob above. Never edit them: a changed byte makes the comparison prove
nothing. The `.py.txt` suffix keeps them out of pytest collection and out of ruff.
