# Release verification scope

Runtime: CPython standard library only. Test host: Linux x86-64, CPython 3.12. Independent protocol client: official Python package `mcp` 1.29.0, used only for verification. All fixtures are invented. No real customer financial data, ABSS application, Clearwater sample database, drivers, cloud client, Network API or user machine was used.

| Scenario | Evidence |
|---|---|
| Genuine MCP lifecycle | Official SDK launches the release entry point as a separate process via local stdio; initialize → initialized → list five tools → call each; unknown customer returns a tool error. Raw-wire test covers rejected undeclared arguments and absent SQL tool, malformed and oversized requests. |
| Financial data | Partial invoice 100−40=60 overdue at 30 Sep, exactly-due and future invoices excluded, applied credit counted in balance not overdue, paid invoice excluded. Customer control 140; P&L gross revenue 150.50 − net expenses 55.25 = 95.25. Integer minor units; >2 decimals rejected, not rounded. |
| Workbook integrity | Flat XLSX with text IDs is accepted; formula/external/merged/filtered sheets and numeric customer/document IDs are rejected. Excel-formatted IDs cannot silently lose meaningful leading zeros. |
| Drafts | Sale/purchase/journal proposals validate in memory; two signed trade lines give a single fictional document at 90 before tax. Balanced journal passed, unbalanced journal rejected. A local staged duplicate and an already known sale ID stop. Fixed synthetic tab-delimited files are emitted only for unchanged shipped fixtures, never for arbitrary inputs. |
| Update safety | Header, source digest, template digest/build, company, conflicting same-time revision, control mismatch, case-colliding document ID, invalid timestamp or corrupted active snapshot fails. Previous accepted snapshot remains unchanged. |
| Operator | Scripted terminal interaction with status/ageing/P&L and a separate interactive profile candidate; derived config uses a concrete Python binary and discrete path arguments, including spaces. |

**Not tested on Windows or ABSS:** native launcher, driver inventory, Windows UIA / legacy accessibility control coverage, exact-build report layouts/semantics, sample-company import behavior, tax, duplicate handling inside ABSS and any real posting. Treat installed-build acceptance as a separate sign-off. An operator attestation is not independent vendor certification.

**Production use is blocked by design** on the write side: review JSON may describe a proposal but isn't an import file. The bundled demonstration TSV is fictional and not a vendor schema.
