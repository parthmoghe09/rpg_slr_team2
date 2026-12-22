# Validation Summary: CEAT SLR flowcharts v1 (2026-10-05)

**Tooling:** Archify v3.0.1 (vendored at `.claude/skills/archify`), run through its CLI with `ARCHIFY_UPDATE_CHECK_DISABLED=1`.

**Mode:** description-based diagrams. No repository-evidence mode, no `--open`, no preview server, and no brand-logo downloads.

**Checks per diagram:**
- `finalize <type> <spec>.json <spec>.html --quality showcase --json`, which runs the validate, deliver, strict check, and browser-check gates (real headless Chrome).
- `visual-check <spec>.html --summary --require-provenance`, which captures 1440×900 and 2048×1320 screenshots in both light and dark.

## Results

| Diagram | Type | validate | deliver | check | browser-check | visual-check | Perceptual review |
|---|---|---|---|---|---|---|---|
| slr-master-architecture | architecture | pass | pass | pass | pass | pass (0 diagnostics) | inspected (dark) |
| slr-ui-navigation | workflow | pass | pass | pass | pass | pass | inspected (light). 1 advisory detour remains, see below |
| slr-ui-interactions | workflow | pass | pass | pass | pass | pass | inspected (light, dark 2048) |
| slr-backend-inference | workflow | pass | pass | pass | pass | pass | inspected (dark) |
| slr-backend-endpoints | architecture | pass | pass | pass | pass | pass | inspected (light) |
| slr-ml-data-lineage | dataflow | pass | pass | pass | pass | pass | inspected (dark) |
| slr-ml-training-validation | workflow | pass | pass | pass | pass | pass | inspected (light) |
| slr-prediction-sequence-load | sequence | pass | pass | pass | pass | pass | inspected (light) |
| slr-prediction-sequence-inference | sequence | pass | pass | pass | pass | pass | inspected (dark) |
| slr-whatif-sequence | sequence | pass | pass | pass | pass | pass | inspected (dark) |
| slr-model-lifecycle | lifecycle | pass | pass | pass | pass | pass | inspected (light) |
| slr-deployment-security | architecture | pass | pass | pass | pass | pass | inspected (dark) |

"Inspected" means I looked at the captured screenshots for readability, overlapping elements, label legibility and correct status styling. It is a human-style review of the captures, not an Archify certification. Archify itself reports `visualReview: "pending"` for captures.

## Interactive behaviour (manual, built-in browser over a loopback copy)

These checks were run on `slr-master-architecture.html` and `slr-whatif-sequence.html`, served on `127.0.0.1:8765` from a scratch copy:
- **Page load:** the page loads, the expected 13 nodes render, and no console errors appear.
- **Network:** zero external network requests.
- **Theme toggle:** switches light to dark (`data-theme` changed).
- **Export menu:** opens and lists PNG, JPEG, WebP, SVG (auto/light/dark), share cards and WebM. No export was triggered, so no file was downloaded.
- **Other controls:** PATH, LENS, search, presentation and zoom controls are present. I did not exercise each of them individually.

## Repairs made during authoring

Each repair followed Archify's supported fixes:
- **ui-navigation:** ambiguous corridors in the sidebar fan-out and a route crossing. Fixed by moving the root and invalid-login nodes to other lanes and removing pinned sides.
- **backend-inference:**
  - The edge id `500-null` was invalid under the schema pattern; renamed `error-to-null`.
  - An advisory detour on the 422 branch became a straight route.
- **ml-data-lineage:**
  - A 7 px micro-segment was fixed with a straight route.
  - Desktop readability needed the canvas narrowed to 1080 px.
- **ml-training-validation:** desktop readability; nodes narrowed from 156 to 140 px.
- **Prediction sequence:**
  - **The problem:** a single 24-message sequence can't satisfy both the readability limit (width ≤ 1085 px) and the viewport limit (height ≤ 696 px at that width).
  - **The fix:** it was split into `slr-prediction-sequence-load` and `slr-prediction-sequence-inference`, with no steps dropped.
  - **Archived:** the superseded single file was moved out of this folder.
- **whatif-sequence:** one implicit message (the page reading baseline state) was folded into the first message's note so the legend fits.
- **model-lifecycle:** two resolved crossovers were removed by repositioning API startup and using a right-channel route.
- **All workflows, the dataflow, architectures and one sequence:** Archify's default legend wording (for example "Agent logic" and "Context / trace") was relabelled to project-accurate terms through `meta.legend.entries`.

## Remaining gaps and limitations

1. **ui-navigation:** the `root → guard` "persisted auth" route keeps an advisory 3-bend detour (no crossing). A straight route created real crossings, so the auto route was kept.
2. **Sequence message `note` text** only appears on interaction, not at default zoom. The key conditions are repeated in each diagram's cards.
3. **Video guidelines:** the YouTube transcript could not be loaded in the browser; the user supplied it. Its concrete guidance (one primary path, a bounded set of core components, dependencies and boundaries, supporting detail in cards, interactive HTML output) is applied. The video's description links a different repository (`archify/archify`, `archify.dev`) from the installed `tt-a1i/archify`; it was not followed.
4. **Source evidence lives in `EVIDENCE_INDEX.md`**, not in Archify's verified `sources` mode, because the relevant code is uncommitted.
5. **Archify receipts contain absolute local paths.** The sidecar `*.finalize.json`, `*.browser-check.json`, `*.delivery.json`, `*.finalize-summary.json` and `visual-check/*/*.json` files include the user's local path (for example `C:\Users\<name>\...`). The HTML and spec JSON files do not. Do not commit or share the receipts without review; consider gitignoring them.
6. **Not exercised in the browser:** export file contents, share cards, WebM recording, and every viewer keyboard shortcut.
7. **The application was not changed.** All 261 previously fingerprinted app, model and report files are byte-identical; the only new path in `git status` is `documentation/`. Nothing was staged or committed.
