# Maintainers

| Name | GitHub | Role | Subsystems |
|---|---|---|---|
| Johnathon Isaac Tigges | [@itigges22](https://github.com/itigges22) | Lead maintainer, release authority, security contact | All (endpoint, TUI, CLI, v3-service, sandbox, inference, CI/release) |
| Anuj Kumar Sah | [@Anuj-72](https://github.com/Anuj-72) | Triager; first reviewer on client pull requests and the go-to for client issues | IDE clients (`clients/extensions/vscode`, `clients/extensions/jetbrains`) |

Roles, what each can and can't do, and how people move between them are
in the [trust ladder](../../.github/GOVERNANCE.md#trust-ladder).

**Client code ownership.** `clients/extensions/vscode/` and
`clients/extensions/jetbrains/` join [CODEOWNERS](../../.github/CODEOWNERS) with the
Reviewer rung, because GitHub only treats an account with write access as
a code owner. Until then @Anuj-72 triages the client issues and reviews
client pull requests without an approval that counts towards `staging` or
`main`; that approval stays with the lead.

**Open seats.** The project is looking for co-maintainers, in order of
need:

1. **Release engineering / CI** — able to cut a release from
   `docs/project/RELEASE.md` without help (this is the bus-factor-1 gap).
2. **V3** — the candidate generation and selection pipeline.
3. **Endpoint / protocol** — the Go endpoint, its Chat Completions interface and the SSE contract.

Security contact: GitHub Security Advisories (see
[SECURITY.md](../../.github/SECURITY.md)). If advisories are unavailable, open a
minimal issue saying "security — need private channel" without details
and the maintainer will provide one.
