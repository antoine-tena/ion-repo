"use strict";

const fs = require("node:fs/promises");
const path = require("node:path");
const vscode = require("vscode");
const {
  formatStatusBar,
  mergeFindings,
  parseSarif,
  parseScoreJson,
} = require("./parser");
const { runFix, runScoreJson } = require("./runner");
const {
  IonRepoCodeActionProvider,
  buildDiagnosticsByFile,
} = require("./diagnostics");

/**
 * Activate the ion-repo VS Code extension.
 *
 * @param {import("vscode").ExtensionContext} context
 */
function activate(context) {
  const diagnosticCollection = vscode.languages.createDiagnosticCollection("ion-repo");
  const output = vscode.window.createOutputChannel("ion-repo");
  const statusBar = vscode.window.createStatusBarItem(
    vscode.StatusBarAlignment.Left,
    100
  );
  statusBar.command = "ionRepo.refreshScore";
  statusBar.text = "ion-repo: …";
  statusBar.show();

  let findingMetadata = new WeakMap();
  let saveTimer = null;

  function getWorkspaceRoot() {
    const folders = vscode.workspace.workspaceFolders;
    if (!folders || folders.length === 0) {
      return null;
    }
    return folders[0].uri.fsPath;
  }

  function getConfig() {
    const cfg = vscode.workspace.getConfiguration("ionRepo");
    return {
      executable: cfg.get("executable", "ion"),
      runOnSave: cfg.get("runOnSave", true),
      sarifPath: cfg.get("sarifPath", ""),
    };
  }

  async function refresh() {
    const root = getWorkspaceRoot();
    if (!root) {
      statusBar.text = "ion-repo: no folder";
      diagnosticCollection.clear();
      return;
    }

    const { executable, sarifPath } = getConfig();
    statusBar.text = "ion-repo: checking…";

    try {
      const rawJson = await runScoreJson(root, executable);
      let report = parseScoreJson(rawJson);

      if (sarifPath) {
        const resolvedSarif = path.isAbsolute(sarifPath)
          ? sarifPath
          : path.join(root, sarifPath);
        try {
          const sarifText = await fs.readFile(resolvedSarif, "utf8");
          report = mergeFindings(report, parseSarif(sarifText));
        } catch (err) {
          output.appendLine(`SARIF read skipped (${resolvedSarif}): ${err.message}`);
        }
      }

      const { byFile, findingMetadata: nextMeta } = buildDiagnosticsByFile(
        report.findings,
        root,
        vscode
      );
      findingMetadata = nextMeta;

      diagnosticCollection.clear();
      for (const entry of byFile.values()) {
        diagnosticCollection.set(entry.uri, entry.diagnostics);
      }

      const bar = formatStatusBar(report);
      statusBar.text = bar.text;
      statusBar.tooltip = bar.tooltip;
    } catch (err) {
      statusBar.text = "ion-repo: error";
      statusBar.tooltip = `ion-repo failed: ${err.message}`;
      output.appendLine(`[error] ${err.message}`);
    }
  }

  async function executeFix(ruleId, workspaceRoot) {
    const root = workspaceRoot || getWorkspaceRoot();
    if (!root) {
      return;
    }
    const { executable } = getConfig();
    try {
      const { stdout, stderr } = await runFix(root, ruleId, executable);
      if (stdout) {
        output.appendLine(stdout);
      }
      if (stderr) {
        output.appendLine(stderr);
      }
      await refresh();
    } catch (err) {
      output.appendLine(`[fix error] ${err.message}`);
      vscode.window.showErrorMessage(`ion-repo fix failed: ${err.message}`);
    }
  }

  const provider = new IonRepoCodeActionProvider(
    vscode,
    () => findingMetadata,
    getWorkspaceRoot
  );

  context.subscriptions.push(
    diagnosticCollection,
    output,
    statusBar,
    vscode.languages.registerCodeActionsProvider({ scheme: "file" }, provider, {
      providedCodeActionKinds: [vscode.CodeActionKind.QuickFix],
    }),
    vscode.commands.registerCommand("ionRepo.refreshScore", refresh),
    vscode.commands.registerCommand("ionRepo.fixRule", (ruleId, root) =>
      executeFix(ruleId, root)
    ),
    vscode.commands.registerCommand("ionRepo.fixAll", () =>
      executeFix(null, getWorkspaceRoot())
    ),
    vscode.commands.registerCommand("ionRepo.openDocs", (url) => {
      if (typeof url === "string" && url) {
        vscode.env.openExternal(vscode.Uri.parse(url));
      }
    }),
    vscode.commands.registerCommand("ionRepo.showOutput", () => output.show()),
    vscode.workspace.onDidSaveTextDocument(() => {
      if (!getConfig().runOnSave) {
        return;
      }
      if (saveTimer) {
        clearTimeout(saveTimer);
      }
      saveTimer = setTimeout(() => {
        refresh();
      }, 500);
    })
  );

  refresh();
}

function deactivate() {}

module.exports = {
  activate,
  deactivate,
};
