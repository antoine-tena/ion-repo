"use strict";

const { describe, it } = require("node:test");
const assert = require("node:assert/strict");
const {
  IonRepoCodeActionProvider,
  buildDiagnosticsByFile,
} = require("../src/diagnostics");
const { buildArgs, runFix, runScoreJson } = require("../src/runner");

function createVscodeMock() {
  class Range {
    constructor(startLine, startChar, endLine, endChar) {
      this.start = { line: startLine, character: startChar };
      this.end = { line: endLine, character: endChar };
    }
  }
  class Diagnostic {
    constructor(range, message, severity) {
      this.range = range;
      this.message = message;
      this.severity = severity;
    }
  }
  class CodeAction {
    constructor(title, kind) {
      this.title = title;
      this.kind = kind;
    }
  }
  return {
    DiagnosticSeverity: { Error: 0, Warning: 1, Information: 2, Hint: 3 },
    CodeActionKind: { QuickFix: "quickfix" },
    Range,
    Diagnostic,
    CodeAction,
    Uri: {
      file: (p) => ({ fsPath: p, toString: () => `file://${p}` }),
      parse: (u) => ({ toString: () => u }),
    },
  };
}

describe("buildDiagnosticsByFile & IonRepoCodeActionProvider", () => {
  it("builds diagnostics on exact lines and provides one-click fix and docs actions", () => {
    const vscodeMock = createVscodeMock();
    const findings = [
      {
        rule: "BARE-EXCEPT",
        title: "No bare except",
        status: "fail",
        why: "Swallows KeyboardInterrupt",
        source: "https://docs.astral.sh/ruff/rules/bare-except/",
        fix: "ion repo fix",
        fixableByScript: true,
        regime: "strict",
        detail: "",
        locations: [{ file: "src/app.py", line: 15, column: 3 }],
      },
      {
        rule: "REPO-MAP",
        title: "Repo map",
        status: "pass",
        why: "Ok",
        source: "",
        fix: "by judgment",
        fixableByScript: false,
        regime: "review",
        detail: "",
        locations: [{ file: "CLAUDE.md", line: 1, column: 1 }],
      },
    ];

    const { byFile, findingMetadata } = buildDiagnosticsByFile(
      findings,
      "/workspace",
      vscodeMock
    );

    assert.equal(byFile.size, 1);
    const entry = byFile.get("file:///workspace/src/app.py");
    assert.ok(entry);
    assert.equal(entry.diagnostics.length, 1);

    const diag = entry.diagnostics[0];
    assert.equal(diag.range.start.line, 14);
    assert.equal(diag.range.start.character, 2);
    assert.equal(diag.severity, vscodeMock.DiagnosticSeverity.Error);
    assert.equal(diag.source, "ion-repo");
    assert.equal(diag.code.value, "BARE-EXCEPT");

    const provider = new IonRepoCodeActionProvider(
      vscodeMock,
      () => findingMetadata,
      () => "/workspace"
    );
    const actions = provider.provideCodeActions({}, diag.range, {
      diagnostics: [diag],
    });
    assert.equal(actions.length, 2);
    assert.equal(actions[0].title, "Fix with ion-repo (BARE-EXCEPT)");
    assert.equal(actions[0].isPreferred, true);
    assert.equal(actions[0].command.command, "ionRepo.fixRule");
    assert.deepEqual(actions[0].command.arguments, ["BARE-EXCEPT", "/workspace"]);
    assert.equal(actions[1].command.command, "ionRepo.openDocs");
  });
});

describe("runner", () => {
  it("builds CLI args for ion vs ion-repo executables", () => {
    assert.deepEqual(buildArgs("ion", ["score", "--json"]), [
      "repo",
      "score",
      "--json",
    ]);
    assert.deepEqual(buildArgs("/usr/local/bin/ion-repo", ["score", "--json"]), [
      "score",
      "--json",
    ]);
  });

  it("invokes execFile for runScoreJson and runFix", async () => {
    const calls = [];
    const fakeExec = (cmd, args, opts, cb) => {
      calls.push({ cmd, args, cwd: opts.cwd });
      cb(null, '{"score":100,"findings":[]}', "");
    };

    const out = await runScoreJson("/repo", "ion", { execFile: fakeExec });
    assert.equal(out, '{"score":100,"findings":[]}');
    await runFix("/repo", "BARE-EXCEPT", "ion-repo", { execFile: fakeExec });

    assert.deepEqual(calls, [
      { cmd: "ion", args: ["repo", "score", "--json"], cwd: "/repo" },
      { cmd: "ion-repo", args: ["fix", "--rule", "BARE-EXCEPT"], cwd: "/repo" },
    ]);
  });
});
