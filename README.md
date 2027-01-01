# ABSS Export Bridge · 0.3 Windows operator pilot

The bridge is independent of ABSS. Keep your current paid subscription. It validates copies of your deliberately exported accounting reports against independent source controls, serves dated snapshot queries to a trusted **local stdio MCP client**, and prepares local review packets. Reports never connect to ABSS. **Journals can be imported into ABSS, but only one at a time and only after you approve each one** (see Direct journal import). There is no connection to LHDN and no remote or mobile connector.

## License

The original project software and associated documentation are released under the [MIT License](LICENSE). Keep the license and copyright notice with copies or substantial portions of the software, including redistributed source or pilot ZIPs. [NOTICE.md](NOTICE.md) describes independent-project status, vendor names and separately licensed third-party verification dependencies. This license does not confer rights in ABSS/MYOB trademarks or proprietary vendor materials and does not imply vendor affiliation or certification.

## Direct journal import (new in 0.3)

An MCP client can propose a general journal, and you approve it on your PC. The bridge then imports it through ABSS's own ODBC Direct driver. MCP tools cannot approve or import anything themselves. Reports still come from exported files, and sales, purchases, tax and e-Invoices are not imported.

1. Double-click **ABSS-IMPORT.cmd** and choose **R** to rehearse. This imports test journals into a temporary copy of the Clearwater sample company and checks them. Your files are not touched. ABSS opens and closes by itself; the whole rehearsal takes about 20 seconds.
2. Choose **S** to pick your company file. Restart your MCP client afterwards so it sees the new tools.
3. Ask your MCP client to propose a journal. It appears in ABSS-IMPORT.cmd as J001, J002 and so on.
4. Save your work and close ABSS. Type the ID, check the journal, and type its total to import it.

For each import the bridge checks the company, accounts, lock period and journal number, saves a backup, imports, then reads the journal back and compares every line.

| Status | Meaning |
|---|---|
| imported | ABSS stored exactly what you approved |
| rejected, not_sent | Nothing was added to ABSS; fix the cause and approve again |
| needs_review, importing | ABSS stored something different, or the outcome is unknown. Look in ABSS. It is never sent again; type its ID to recheck |

**Real company files.** ABSS must have activated the file and registered it for ODBC access. Writing also needs an ABSS developer key file, which Setup asks for. The sample company needs neither.

**Limits.** Journal numbers are 1 to 8 letters or digits. Text is plain English characters. A journal has 2 to 100 lines, in the company's own currency, with the non-taxable code N-T. ABSS lets a journal post to control accounts such as Trade Debtors, which can put them out of step with customer balances, so check those accounts before approving. Backups contain your full company file and are kept in the workspace under `abss/backups` until you delete them.

**Security.** Your ABSS password is asked for each time and never saved. The approval step stops an MCP client from importing, but not an agent that you allow to run commands on your PC. The bridge starts ABSS with ordinary user rights, not administrator rights, for the import only.

## Start in five minutes

1. Extract the whole ZIP into a trusted, physically local folder. Open **START-HERE.html** for the short illustrated workflow. An approved Windows Python 3.11+ installation is required; Python 3.12 was verified on Linux. No pip installations, admin rights, driver, subscription change, or internet access is required by the program. If Python or files are missing, the launcher explains how to proceed.
2. Double-click **START.cmd** and choose **D**, or directly double-click **DEMO.cmd**. This opens the fixed fictional demonstration in a separate browser window. The header always identifies the workspace mode. The console remains open. If your browser fails to open automatically, open the local URL printed in that console in your own browser, not another person's device. Do not share this address.
3. Overview should show **MYR 60.00 overdue**, **MYR 140.00 open receivables**, and **MYR 95.25 net profit** (fictional figures). The separate Overdue invoices page shows S-100 (MYR 100 less MYR 40 already applied) as at 30 Sep 2026. An invoice due that day, a future invoice, a fully paid invoice and the credit are not overdue. Customer balance lets you filter the exact customer ID ACME. The signed total is 60 + 30 + 70 − 20 = MYR 140.00.
4. Draft reviews: choose sale.json and its matching template, preview MYR 100 and −10 discount (MYR 90 before tax), then explicitly save or cancel. Demo-only TSV and review JSON are created only for the exact supplied fictional records. Repeating the same reference stops and will not make another artifact. Do **not** import any demonstration TSV into ABSS.
5. MCP connection shows the stdio launch command and arguments, with Copy configuration. Use only a locally running compatible and approved MCP host; a cloud model or remote client may forward what it reads. This app does not install a connector into ChatGPT Android/web.
6. Click **Quit** to stop the local browser companion. Closing the tab alone does not stop it; the console Ctrl+C also stops it. The local UI server automatically stops after 30 minutes without API requests. An independently started MCP process is separate; close its client to stop it.

### Browser UI and local safety

START.cmd opens a choice menu rather than accessing real exports by default. DEMO.cmd always selects a separate fixed fictional workspace. WORKSPACE.cmd asks before opening the private local workspace. No real company is read by default. The interactive UI opens only for the requested `gui` command, on a random **127.0.0.1** port with an unguessable per-launch local session token, strict same-origin/Host enforcement, and no public/remote endpoint. The token initially appears in the local URL fragment (not an HTTP query or request log) then is retained in tab session storage. The server never logs the token or request data. The private browser session controls only this workspace; never forward the local address or token. Browser navigation and calls to remote sites are not needed. There is no remote MCP network listener. Different UI launches have independent session tokens, and duplicate draft writes stop at the workspace lock/reference reservation. If the browser loses the session, reopen the launcher; saved exports and reviews remain local.

## Bring in a permitted test-company export

1. Record **Help → About** product name, Malaysian edition, full version/build and Windows architecture separately. Never share a license serial, company file or unnecessary customer records. Start with the vendor's local installed sample/test company and approved backups. This package contains no proprietary sample or ABSS installer. Actual Windows and the installed ABSS build were not available for testing; exact-build acceptance is still required.
2. Quit the demo. Choose **W** in START.cmd, or open **WORKSPACE.cmd** and confirm. The private workspace defaults to `%LOCALAPPDATA%\ABSS-Export-Bridge`. The fixed demonstration defaults to `%LOCALAPPDATA%\ABSS-Bridge-Synthetic-Demo-v02`, a distinct folder. The header identifies the mode; Help & safety shows the local workspace path. Program files and workspace are separate. If changing version/company, use a separate workspace (see below); do not mix records.
3. Go to **Reports & setup**. Copy just one selected export with the file picker, or put a copy in the workspace's `inbox` and choose Refresh. The original export is never modified. The bridge refuses overwrites; use a distinct filename for a new snapshot. Pick the actual format and report type; click Inspect and continue. Workbook restrictions and required fields are below.
4. Fill the guided mapping form. Confirm the exact edition/build, company, date, export timestamp with timezone, exact one-to-one column mapping and independent totals from the ABSS source report. Enter each customer control as `CustomerID=amount`, one per line, or leave blank only for a zero-row report. For P&L enter its period start and report subtotals. Don't derive reconciliation controls from the working copy. The wizard retains entered values when correcting an error or stepping back and re-inspecting the identical source; changing the source resets the form. Save a new profile (unique .control.json name). Nothing is active at this stage.
5. The next screen shows the reviewed snapshot provenance and reconciliation controls. Confirm **Activate profile** only after review; a changed profile/source or differing edition/build/company stops. This does not alter ABSS. Return to Overview and use the dated report tools. P&L and AR can have different dates, with separate provenance. A missing report or customer is unavailable, not zero. Refresh only reloads activated copies; it doesn't contact ABSS. Re-export and re-activate as needed.
6. The Draft reviews page shows recognized draft and template files only. Copy your operator-controlled draft, verified template profile and header as separate files. Choose matching draft and template, preview and confirm a review packet. The staged draft is bound to the exact previewed data and current template checks; changed data is refused. Reviews can be found in `reviews` within the displayed workspace. There is **no production import** even after verification.
7. MCP connection requires a separate privacy acknowledgement in the private mode before fields can be copied. Copy into your approved local host's configuration. Its settings may differ; map the command and individual arguments. Do not give an untrusted client real export data.

### Command-line fallback and version-specific folders

Run from the fully extracted directory in Command Prompt, with your approved interpreter (use `python` if the Python launcher `py` is unavailable):

```bat
py -3 -I bridge.py gui --demo
py -3 -I bridge.py --workspace "%LOCALAPPDATA%\ABSS-Test-NewBuild" gui
py -3 -I bridge.py --workspace "%LOCALAPPDATA%\ABSS-Bridge-MyDemo" demo
py -3 -I bridge.py --workspace "%LOCALAPPDATA%\ABSS-Bridge-MyDemo" overdue
py -3 -I bridge.py --workspace "%LOCALAPPDATA%\ABSS-Bridge-MyDemo" config
```

The CLI `demo` command requires a fresh folder; then use query commands. The previous terminal menu and CLI are retained for manual advanced operations, but the updated GUI is the primary operator interface. Local MCP service mode remains `serve` over stdio only; starting it never opens the browser listener.

### Report formats

Pilot formats: UTF-8 CSV with comma delimiter, UTF-8 TXT/TSV with tab delimiter, or one visible, flat XLSX sheet containing values. Max 4 MB, 10,000 detail rows and 64 columns. Use text for document IDs/dates/codes, ISO dates (YYYY-MM-DD), decimal point, no thousands separator or literal currency symbol. Native Excel date serials and formatted numeric identifiers with padded zeroes are not usable as identities/dates: convert and visually compare as text against ABSS. No XLS, macros, formulas, external links, subtotals, grouped headings, hidden rows, merged cells, title pages or multiple worksheets. A flat working copy is acceptable; retain the original securely. Do not omit, guess or silently modify values. If a native report lacks a required field or cannot be reconciled, that report tool is unavailable until a supported source is supplied.

### Report contract

| Report | Required detail fields | Independent controls |
|---|---|---|
| AR | Stable customer ID; unique document ID within customer; type `invoice` or `credit`; issue date; due date (blank on credits); signed original, signed applied and signed open amount. For invoices, gross > 0 and 0 ≤ applied ≤ gross. For credits, gross < 0 and gross ≤ applied ≤ 0. In all cases, gross − applied = open. Invoice due dates cannot predate issue. | Exact detail-row count, each customer’s signed open total, signed report grand total as at cutoff. Aging uses the snapshot date, **not today**. |
| P&L | One detail row per stable account ID + account name; section `revenue` or `expense`; signed MYR amount for the exact stated period. Positive expenses subtract from profit; contra lines may be negative. Include all components in the signed source net; reject multi-section reports which cannot reconcile. | Period start and end, row count, total revenue, total expense and net profit. No balance sheet, tax logic or currency conversion. |
   
The pilot deliberately accepts only an exact set of mapped columns. A header addition or rename should stop activation, not silently discard a new field. A source from a different build or company belongs in a **new** workspace. Don't overwrite authoritative exports.

### MCP tools
   
- `get_status()` lists each accepted snapshot, company, build, currency, as-of/export timestamp, data mode and source/control digests.
- `get_overdue_invoices(offset=0, limit=100)` returns strictly overdue, positive open invoices at the report date, sorted oldest-due first. Total/count cover all matching invoices, not only the page. `next_offset=null` means no further page.
- `get_customer_balance(customer_id)` returns the signed open-item total for that exact case-sensitive customer ID in the AR report; it cannot establish balances outside that report.
- `get_profit_and_loss()` returns the source period's signed revenue, expense and net, only from an accepted P&L.
- `list_abss_accounts()`, `propose_journal_import(number, date, memo, lines)` and `get_journal_import_status(id)` appear only after Setup in ABSS-IMPORT.cmd. Proposing writes a file in the workspace; it does not touch ABSS.
- `preview_draft(draft)` checks a JSON proposal in memory; it neither reserves a document ID nor suggests the document exists. A journal requires two different account IDs, positive debits/credits on separate sides, and matching totals. No tax calculation, posting rules, e-Invoice validation or creation.
   
No tool accepts an arbitrary path, driver command, UI operation, query or SQL. Tools do not change active reports or write drafts. Treat free text returned by a report as untrusted data, not instructions.

### Drafts and duplicate policy
   
Copy your operator-reviewed draft and exact-build template profile into `inbox`. Use the Draft reviews GUI, or CLI `preview draft.json` then `stage draft.json template.json`. For real or custom inputs only JSON **review packets** are generated under `reviews`: normalized rows, approved column mapping, signed amounts, source provenance and template digest. They are intentionally **not** ABSS import files. The invented headers in `examples` cannot be used in a real workspace. A real workspace requires a header-only copy of the operator’s exact-edition/build template, full one-to-one supported field mapping, independently documented test-company verification recorded in `evidence`, and `verification: operator_test_company_verified`. That field is an **operator attestation**, not vendor certification. Unsupported real fields (e.g. tax, inventory, e-Invoice or journal flags) block staging; there is no “guess nearest field” path. This v0.2 has no production import mode even after verification. The fictional GUI's **Save fictional review + TSV** / CLI `demo-file sale.json sale.template.json` action demonstrates delimited file generation solely for the unchanged shipped fictional fixtures; it deliberately refuses other real or custom records. No invented layout should be imported into ABSS.
   
A staged ID is reserved per workspace, transaction type and case-insensitive document ID. A sale also checks the active AR snapshot for that ID. This is **not** global deduplication against ABSS (includes paid/archived purchases, prior runs on other machines, backups and other workspaces). Before any separate manual process, search the actual register and check the import Conclusion/error log. If an import might already have succeeded or partially succeeded, **stop**, reconcile document ID, company, date, lines and totals, and do not retry. Never “fix” a refusal by inventing a new ID or deleting the prior review. Bank postings, accounts payable, stock, tax, currency conversion and e-Invoice submission are outside scope.
   
### Optional Windows diagnostics (not required for reports)
   
Windows PowerShell on your own Windows machine, normal user, only if company policy permits. No elevation, bypass switches, driver installation, ODBC connection, DSN enumeration, credentials or Record-button operation. Results are only local console output. The scripts have not been run against your machine or ABSS.
   
```powershell
.\windows\Inspect-Capabilities.ps1 -Mode Drivers
.\windows\Inspect-Capabilities.ps1 -Mode Controls -TargetProcessId 1234
```
   
Replace 1234 with the **actual PID** of the ABSS window you opened (Task Manager > Details). Driver listing reports only matching registered names and architecture; absence of a match does not rule out other drivers, and presence does not establish an entitlement. For UI discovery, the script checks process product/name and inspects UIA control types and counts. It reads no control names, values, or text and cannot invoke input. A zero/incomplete count may mean a provider doesn't expose those controls, or permission/bitness mismatch. If the UI provider stalls, interrupt the probe; never bypass access controls.
   
## After every ABSS update
   
**Direct import:** install the new ABSS and its matching ODBC driver, then choose **R** in ABSS-IMPORT.cmd. The bridge finds the new versions itself. Until the rehearsal passes, it refuses to import. A change to the Windows date format also needs a new rehearsal: given the wrong date order, ABSS 2.4.1 stored 3 February as 2 March and reported success.
   
**Exported reports:**
   
Keep each old accepted workspace intact as dated evidence. Record the new About/build and any report-template settings. Create a new nonproduction workspace; export the **same test-company fixture** from before and after the update. Compare headers, row counts, dates, per-customer totals, grand totals, document IDs, partial payments, credits and P&L net. Separately compare the overdue **IDs, due dates and overdue total** to ABSS’s own aged receivables at the same cutoff (including an invoice due exactly that day). A correct grand balance does not prove the ageing dates were transcribed correctly. Validate in the sample company before considering a new version profile. If a date format, field or meaning changed, stop rather than transplant the old settings. Updating ABSS won't overwrite this external companion, but an update **can** break report compatibility. No promise of perpetual compatibility.
   
## Privacy, backups and troubleshooting
   
Workspaces are plain local files; they are **not encrypted** by this package. Use a dedicated private, access-controlled, physically local directory on an encrypted volume. Do not use writable-by-others folders, junctions, mapped drives, shared/cloud-synced folders or UNC paths. Workspace hashes flag unexpected file changes, not malicious replacement by someone with the same write rights. Concurrent hostile writers are outside the supported model. Separate users/workspaces/OS ACLs for different companies. Copy a whole quiescent workspace with your approved encrypted backup; only trusted operators can alter the evidence. No telemetry, remote service, auto-updater or data retention service. The local UI runs only while its launcher is active (or until its idle expiry). To remove, close clients and remove the extracted program and its distinct workspaces under your retention policy; ABSS remains untouched.
   
`Stopped` means do not retry blindly. For a header/control mismatch compare against source, make a corrected working copy and record a new profile/export. If two new exports have the exact same export second but differing data the bridge rejects the conflict. For a stale `.operator-lock`, first stop every bridge instance, back up the workspace, inspect active/review state; remove only the empty lock directory when no operator is active. A half-written review must be reconciled before reuse. No rollback-by-editing of snapshots. Do not submit a company file or unredacted financial export for support: a sanitized header, edition/build, exact error and synthetic rows are enough to start.
   
## Tests, evidence and official reference points
   
`python -m unittest discover -s tests -v` exercises accounting, edge cases, menu, protocol and drafts; optional external official Python package `mcp` is used only for an additional independent client test. That test is skipped on machines without the SDK; runtime does not require it. See `evidence/` for release verification and review scope. A successful Linux demo is not validation of the Windows launcher or the installed ABSS platform. The GUI additionally has actual Chromium browser acceptance tests in `tests/browser_acceptance.py` requiring a separately available, approved Playwright/browser test setup; these are not runtime dependencies. See the screenshots and review evidence. The fictional QA test exercised the private-mode wizard with invented records, not a real ABSS export.
   
- [ABSS Connect release notes, 2.3.1](https://absssupport.zendesk.com/hc/en-us/articles/59281796542873) and [2.4.1](https://absssupport.zendesk.com/hc/en-us/articles/64862851290777): edition- and release-specific workflow/field changes. These are not a supported general API or a schema for all later builds.
- [ABSS import/export overview](https://absssupport.zendesk.com/hc/en-us/articles/360007535834) and [ABSS Financio payroll journal import example](https://absssupport.zendesk.com/hc/en-us/articles/37671856629913): selected workflows, not authority to import an arbitrary formatted file.
- [ABSS ODBC support reference](https://absssupport.zendesk.com/hc/en-us/articles/37939563378457): not proof your subscription includes a supported driver.
- [Official MCP stdio transport](https://modelcontextprotocol.io/specification/2025-06-18/basic/transports) and [tool interface](https://modelcontextprotocol.io/specification/2025-06-18/server/tools). Pilot implements the 2025-06-18 stdio tools subset; no remote transport.
