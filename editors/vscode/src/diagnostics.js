"use strict";

const path = require("node:path");
const { formatDiagnosticMessage } = require("./parser");

/**
 * Map a finding's regime to a VS Code DiagnosticSeverity.
 *
 * @param {string} regime
 * @param {typeof import("vscode")} vscodeApi
 */
function severityForRegime(regime, vscodeApi) {
  if (regime === "strict") {
    return vscodeApi.DiagnosticSeverity.Error;
  }
  return vscodeApi.DiagnosticSeverity.Warning;
}

/**
 * Build a map of file URI string -> { uri, diagnostics } for all failing findings
 * that have at least one location.
 *
 * @param {Array<ReturnType<typeof import("./parser").parseScoreJson>["findings"][number]>} findings
 * @param {string} workspaceRoot
 * @param {typeof import("vscode")} vscodeApi
 * @returns {Map<string, { uri: any, diagnostics: any[], byDiagnostic: WeakMap<object, any> }>}
 */
function buildDiagnosticsByFile(findings, workspaceRoot, vscodeApi) {
  const byFile = new Map();
  const findingMetadata = new WeakMap();

  for (const finding of findings) {
    if (finding.status !== "fail" || !Array.isArray(finding.locations)) {
      continue;
    }

    for (const loc of finding.locations) {
      const absPath = path.isAbsolute(loc.file)
        ? loc.file
        : path.join(workspaceRoot, loc.file);
      const uri = vscodeApi.Uri.file(absPath);
      const key = uri.toString();

      const zeroLine = Math.max(0, loc.line - 1);
      const zeroCol = Math.max(0, loc.column - 1);
      const range = new vscodeApi.Range(
        zeroLine,
        zeroCol,
        zeroLine,
        Number.MAX_SAFE_INTEGER
      );

      const diagnostic = new vscodeApi.Diagnostic(
        range,
        formatDiagnosticMessage(finding),
        severityForRegime(finding.regime, vscodeApi)
      );
      diagnostic.source = "ion-repo";
      if (finding.rule) {
        diagnostic.code = finding.source
          ? { value: finding.rule, target: vscodeApi.Uri.parse(finding.source) }
          : finding.rule;
      }

      findingMetadata.set(diagnostic, finding);

      if (!byFile.has(key)) {
        byFile.set(key, { uri, diagnostics: [] });
      }
      byFile.get(key).diagnostics.push(diagnostic);
    }
  }

  return { byFile, findingMetadata };
}

/**
 * CodeActionProvider that exposes one-click scripted fixes (`ion repo fix --rule`)
 * and documentation links for ion-repo diagnostics.
 */
class IonRepoCodeActionProvider {
  /**
   * @param {typeof import("vscode")} vscodeApi
   * @param {() => WeakMap<object, any>} getMetadata
   * @param {() => string | null} getWorkspaceRoot
   */
  constructor(vscodeApi, getMetadata, getWorkspaceRoot) {
    this.vscode = vscodeApi;
    this.getMetadata = getMetadata;
    this.getWorkspaceRoot = getWorkspaceRoot;
  }

  /**
   * @param {any} _document
   * @param {any} _range
   * @param {{ diagnostics: any[] }} context
   */
  provideCodeActions(_document, _range, context) {
    const metadata = this.getMetadata();
    const workspaceRoot = this.getWorkspaceRoot();
    const actions = [];

    for (const diagnostic of context.diagnostics) {
      if (diagnostic.source !== "ion-repo") {
        continue;
      }
      const finding = metadata.get(diagnostic);
      if (!finding) {
        continue;
      }

      if (finding.fixableByScript && finding.rule && workspaceRoot) {
        const fixAction = new this.vscode.CodeAction(
          `Fix with ion-repo (${finding.rule})`,
          this.vscode.CodeActionKind.QuickFix
        );
        fixAction.diagnostics = [diagnostic];
        fixAction.isPreferred = true;
        fixAction.command = {
          command: "ionRepo.fixRule",
          title: `Fix ${finding.rule}`,
          arguments: [finding.rule, workspaceRoot],
        };
        actions.push(fixAction);
      }

      if (finding.source) {
        const docsAction = new this.vscode.CodeAction(
          `Open why & docs (${finding.rule})`,
          this.vscode.CodeActionKind.QuickFix
        );
        docsAction.diagnostics = [diagnostic];
        docsAction.command = {
          command: "ionRepo.openDocs",
          title: `Open docs for ${finding.rule}`,
          arguments: [finding.source],
        };
        actions.push(docsAction);
      }
    }

    return actions;
  }
}

module.exports = {
  IonRepoCodeActionProvider,
  buildDiagnosticsByFile,
  severityForRegime,
};
