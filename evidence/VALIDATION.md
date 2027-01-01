# v0.2 verification and scope

The UI review used only fabricated records. No actual ABSS software, real export, database, credentials, user machine or LHDN connection was used.

**Host:** Linux x86-64; CPython 3.12; Chromium 152.0.7977.0, through Python Playwright. The browser binary was a temporary test-only installation from the pinned `@sparticuz/chromium@152.0.0` package. The release contains no browser, npm package, Python environment, external assets or runtime dependency beyond approved CPython 3.11+. Core MCP tests used official Python MCP SDK 1.29.0 as an independent test-only client.

## Automated verification
- 46 in-tree unit, accounting, adversarial, CLI, official MCP stdio and HTTP/operator tests. All passed without skips.
- Three additional actual Chromium end-to-end suites. All passed. They exercise desktop and narrow layout, fictional demo, missing selection, upload, saved profile/back and refresh persistence, invalid controls preserving the form and scrolling the error into view, reviewed activation with cancellation, draft stage cancellation, fixed demo file, duplicate refusal, delayed preview with selection disabled, reload and two tabs, isolated local sessions, and private MCP privacy acknowledgement.
- HTTP tests independently inspect token/origin/host rejection, two GUI processes, separate session tokens, mode restrictions, actual profile digest change refusal, and concurrent duplicate review behavior (exactly one accepted and one refused, two total files from the one valid fictional review).
- Existing financial verification retained from v0.1, including precise MYR totals, source/header/build integrity, no live data, no posting.
- The v0.2 independent review report gives additional checks, findings and residual constraints. Historical v0.1 review reports are explicitly marked V01.

## Screenshots
Actual browser captures in `screenshots/`: 01/02/03/05 use the fixed fictional demo; 06 is a fresh private-mode workspace; 07/08 exercise private-mode onboarding with a fictional QA company and invented controls. These do not establish a real ABSS report format or test company result. No screenshot contains real accounting records, local session token or actual user directory.

**Still to verify:** native Windows .cmd startup, the user's installed Malaysia edition/build and actual export templates, vendor sample-company acceptance, real ODBC entitlement, Windows UIA, and any actual ABSS workflow. Interface defects found were repaired and tested; no claim that arbitrary future UI or platform bugs are impossible. The MCP server is not a remote/mobile connector.
