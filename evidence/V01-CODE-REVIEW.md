# Independent code review · Windows export pilot v0.1

A separate reviewer inspected the implementation and ran checks beyond the author's tests. No release-blocking issue remained **within the deliberately limited snapshot/draft pilot** after the fixes. This review does not establish ABSS or Windows integration, authorization, vendor support, security certification or production readiness.

| Finding | Change and recheck |
|---|---|
| High: a numeric cell formatted with leading zeros in a real XLSX workbook could become the wrong invoice ID without changing any totals. | XLSX numeric cells are now distinguishable from string cells and permitted **only for money fields**. Customer, document, account IDs and non-amount fields must use text (or a supported date representation). Independent real XLSX recheck and regression cases for formatted numeric IDs and valid numeric money cells. |
| Medium: malformed UTC offset minutes could be normalized by the Python date parser rather than refused. | Explicit hour/minute range checks reject +08:60 and −00:60. |
| Medium: a JSON parser's plain ValueError or malformed Unicode input could end a local MCP session. | Normalize invalid/oversized numeric literals, non-finite numbers and invalid character encodings; reject the message with a parse error, then successfully answer the next request. |
| Product gap: review JSON alone did not demonstrate delimited file generation. | Separate operator-only staged output for exact, unchanged, shipped fictional fixtures. Independent read-back of sales, purchase and journal TSV confirmed one reference across two lines, MYR 90 per trade or debit/credit side, no actual ABSS import or posting. Changed records/profile/template, real-flagged workspace, repeated call and preexisting output were refused. |
| Acceptance gap: AR grand total does not prove due-date transcription. | Guide now requires comparison of overdue document IDs, due dates and overdue total with the application's own ageing report at the same cutoff. |

The reviewer's independent 600-document comparison with a Decimal-based reference calculation matched the pilot's balances and ageing. The official Python MCP client also completed an independent-process lifecycle/queries in the main suite. The supplied `TESTS.txt` is the maintainable in-tree test run; the 600-document reviewer cross-check is additional evidence, not counted as 600 in-tree automated tests.

**Limitations intentionally retained:** no actual ABSS import file for arbitrary or live data; user-supplied exact-edition/build templates yield review JSON only. No direct ODBC data reads, UI actions, live Ledger access, e-Invoice submission, remote/mobile connector or ABSS native plug-in. The Windows capability probes are optional diagnostics, not working-integration claims.
