# Security and responsible testing

The companion is limited to operator-approved local copies of exported accounting reports and review-only transaction artefacts.

- Keep the program source separate from private accounting workspaces, which remain local and are outside version control.
- Never commit real accounting records, proprietary ABSS company files, actual customer lists, licenses/serials, bank/tax/e-invoice identifiers, tokens, passwords, API keys or private configuration.
- Use fictional fixtures only. Do not include screenshots of real financial records, local session-token URLs, credentials or personal file paths.
- The web operator interface is only for an explicitly launched local loopback session; MCP stays on stdio. Do not expose it externally or tunnel its port without separately designing and approving authentication/privacy controls.
- If reporting an issue, provide a minimal synthetic reproduction and a sanitized error. Contact the repository owner privately; do not post sensitive material in a public issue.
- Actual Windows and the installed ABSS Malaysia edition/build require test-company acceptance. Direct import covers general journals only, and a person must approve each one. Its workspace holds full backups of the company file, so protect it like the company file itself.
