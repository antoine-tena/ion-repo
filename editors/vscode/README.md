# ion-repo for VS Code

Shows your repository's `ion repo score` and findings directly in VS Code, Cursor, and VSCodium, with each finding's **why** and **one-click fix** right on the line.

No scoring logic lives in the extension: it runs `ion repo score --json` (and optionally reads SARIF 2.1.0 from `ion repo score --sarif`) and delegates scripted fixes to `ion repo fix`.

## Features

- **Status bar score**: live `ion-repo: <score>/100` indicator with pillar breakdown in the tooltip.
- **Inline diagnostics**: failing findings placed on their file and line with their title, `why`, and clickable rule ID linking to the rule's source documentation.
- **One-click fixes**: Quick Fix (`Ctrl+.` / `Cmd+.`) to run `ion repo fix --rule <RULE>` for scripted fixes, or open the rule's documentation.
- **SARIF support**: optionally reads a SARIF 2.1.0 file (`ionRepo.sarifPath`) alongside `ion repo score --json`.

## Requirements

`ion-repo` must be installed and available on your `PATH` (or configured via `ionRepo.executable`).

## Extension Settings

- `ionRepo.executable`: command or path to invoke ion-repo (default: `"ion"`).
- `ionRepo.runOnSave`: re-run `ion repo score --json` on file save (default: `true`).
- `ionRepo.sarifPath`: optional path to a SARIF 2.1.0 file to merge with `ion repo score --json` findings.

## Commands

- `ion-repo: Refresh Score`
- `ion-repo: Fix All Scripted Gaps`
- `ion-repo: Show Output`
