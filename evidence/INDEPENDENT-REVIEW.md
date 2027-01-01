# Independent UI and code review — ABSS Export Bridge 0.2

**Date:** 1 January 2027  
**Verdict:** Pass for the documented, locally operated export/snapshot and draft-review pilot. The new interface was exercised in a real browser; no unresolved blocking bug was found in the tested workflows. Actual Windows startup, installed ABSS Malaysia compatibility and native import remain unverified. No real company records, credentials or ABSS installation were used.

## Original 0.1 review

I reviewed the exact previously delivered ZIP (SHA-256 `2b04a52f1f20799c0dd54ae7948684f1971832a52aba67a518d20558b9896905`) and extracted it independently to a path containing spaces. The following issues were reproduced:

- Invalid menu choices silently redrew the menu; draft preview listed report-control and template JSON alongside actual drafts.
- The real workspace menu displayed a demo-only action; the demo launcher's existing-workspace branch trusted the presence of active.json only. A simulated non-demo workspace opened through the same menu entry point and returned its non-demo status.
- First-run users had to navigate raw JSON, discover the profile wizard, and manually copy files. No prominent mode label or actionable first-run sequence.
- The launcher checked only the Windows Python launcher, not the alternate Python executable/version, and lacked a clear missing-package-file check. The generated MCP configuration correctly initialized an actual stdio process using its absolute, spaced path.

## Review findings in the 0.2 candidate and remediation

The builder implemented a browser-based local operator UI plus new launcher and onboarding guide. I independently reviewed its HTML/CSS/JS, local request service, workspace mode checks, draft/profile identity checks, packaging entry points and documentation. I identified the following issues and rechecked the remediations separately:

| Finding | Remediation and independent verification |
|---|---|
| Pending draft A preview could complete after the operator had chosen B, enabling a save of B even though only A was displayed. Reproduced with actual JS controller in an isolated simulated DOM. | Form controls disable during a pending operation; Save requires the same selected draft/template, preview digest and explicit confirmation identifying the document and amount. Controller recheck refused the race; browser re-selection invalidated prior preview; separate HTTP test refused a mismatched draft digest. |
| Going Back and re-inspecting the same file discarded all previously entered reconciliation data. | Preserve form cache only for identical source, format, kind and hash. Actual browser proved same-source Back retained company name, controls and mapping. |
| Blank independent customer-total field was invalid even for a legitimate zero-row AR report. | Blank is accepted for the zero-row case only if reconciliation succeeds. Actual browser saved and activated an empty AR report with zero totals and no invented customer identifiers. |
| A profile's Review screen identified only its filename. | Review now displays company, date, build, source, controls and profile digest. A changed profile after review is refused at activation; independent request test confirmed no activation on changed file, followed by success after fresh review. |
| Refresh while on page two of an older list could display an invalid `26–5 of 5` range after a new five-row snapshot. Reproduced in JS controller. | Refresh resets paging. Actual browser moved from `26–30 of 30` to `1–5 of 5` after snapshot change. |
| An arbitrary manually copied draft could appear in the supposedly fixed fictional demo. | Demo lists only unchanged bundled fixtures and checks fixed snapshot identities. An invented custom draft was hidden and explicit preview was refused; existing real/demo cross-launches fail closed. |
| Low-contrast input border/focus ring; long form transitions retained prior scroll position and could hide an error or the review heading. | Stronger border/focus treatment; inline failures focus/scroll into view; explicit step transitions focus and scroll to the new step; dialog has accessible labeling and field hints are associated. The final browser walkthrough passed and review screenshot starts at the heading. |

## Actual verification

**Platform:** Linux, CPython 3.12.16, real headless Chromium 152.0.7977.0 exercised using Playwright. The browser was provisioned for testing only, not included as a runtime requirement. Windows batch commands were reviewed statically; Windows was not available. The final launchers include a demo-first choice, explicit private confirmation, error-level cancellation handling, quoted script paths, Python 3.11+ launcher/executable fallback and checks for missing UI assets and key package files.

1. Final frozen independent regression run: `python3 -B -m unittest discover -s tests -q` — **46 tests passed**, no reported skips (2.898 seconds). This includes financial rules, error handling, source/snapshot safety, CLI, official MCP SDK round-trip and loopback service regression tests.
2. Real browser, synthetic demo: overview (MYR 60 overdue, MYR 140 net open receivables, MYR 95.25 net profit), overdue details and disabled previous/next at boundaries, customer filter/balance, P&L, draft switch and automatic template selection, save cancellation with no files created, confirmed save and unchanged duplicate output, local MCP configuration, responsive navigation and Quit cancellation/confirmation. **Passed; 0 uncaught page errors.**
3. Real browser, clean simulated private workspace: empty/unavailable states; attempted missing file showed inline recovery; browser file choice and format auto-selection; report mapping; Back preserving company and controls; deliberate incorrect grand total rejected without profile creation; corrected total saved as candidate only; explicit review showed company and MYR 140 totals; cancel kept inactive; confirm activated; real-mode MCP settings required privacy acknowledgement. **Passed; 0 uncaught page errors.**
4. Independent extra actual-browser run: refresh 30→5 overdue invoices while on page two correctly reset pagination; zero-row AR wizard completed without dummy customer totals; separate P&L workflow mapped, reconciled and activated MYR 95.25 net profit; overview had no page-width overflow at 320, 390, 768 and 1440px. **Passed; 0 uncaught page errors.**
5. Independent actual local GUI process/API run in folders containing spaces: static HTML/JS/CSS served with CSP and no-store; correct demo summaries; source upload/no-overwrite; custom demo draft hidden/refused; preview digest binds draft; duplicate review does not alter output; wrong session/origin refused; real-profile upload/inspect/reconciliation/review/activation; changed reviewed profile refused; synthetic profile in private workspace refused; cross-mode launch refused; generated exact absolute-path configuration started an official JSON-RPC 2.0 MCP initialization. **Passed.**

The final packaged browser acceptance suite was separately rerun: **3/3 passed** in 5.724 seconds, covering the demo desktop/mobile flow, private onboarding and correction, in-flight draft selection, browser reload, and duplicate prevention across two tabs. Screenshots were captured during real browser walks; all records, names and balances are invented. I inspected the desktop overview, narrow overview and wizard/review screens. The final review heading and controls are visible together at desktop width, and the narrow layout stacks financial cards without page overflow.

## Remaining acceptance requirements

The package is an independent external bridge, not a certified native ABSS plug-in. It still has no real import generator, ABSS UI automation, production posting, direct database access, LHDN transmission or live/accounting entitlement validation. The browser service is local loopback only; the separate MCP connection remains local stdio. No claim of ChatGPT Android/web connection is made. Do not import demo TSVs. Windows launchers were source-reviewed but native installation, Windows browser startup, ABSS's test company and its true export/template structures must be tested by the operator before a real workflow. Local files are plaintext and must be protected; an MCP host may forward returned data to its model. After changes to ABSS's build, validate a fresh test-company workspace; no lifetime compatibility guarantee.

**Recommendation:** release 0.2 as the easier, verified browser operator pilot, replacing 0.1's terminal-first experience. Do not describe it as bug-free on every Windows machine or a completed native/live ABSS integration.
