"use strict";

const { describe, it } = require("node:test");
const assert = require("node:assert/strict");
const {
  formatDiagnosticMessage,
  formatStatusBar,
  isScriptedFix,
  mergeFindings,
  parseLocation,
  parseSarif,
  parseScoreJson,
} = require("../src/parser");

describe("parseLocation", () => {
  it("parses file:line and file:line:column", () => {
    assert.deepEqual(parseLocation("src/app.py:42"), {
      file: "src/app.py",
      line: 42,
      column: 1,
    });
    assert.deepEqual(parseLocation("src/app.py:42:7"), {
      file: "src/app.py",
      line: 42,
      column: 7,
    });
  });

  it("defaults line and column to 1 when omitted", () => {
    assert.deepEqual(parseLocation("README.md"), {
      file: "README.md",
      line: 1,
      column: 1,
    });
  });

  it("preserves Windows drive letters and strips file:// URIs", () => {
    assert.deepEqual(parseLocation("C:\\repo\\app.py:10"), {
      file: "C:\\repo\\app.py",
      line: 10,
      column: 1,
    });
    assert.deepEqual(parseLocation("file:///tmp/repo/a.py:3"), {
      file: "/tmp/repo/a.py",
      line: 3,
      column: 1,
    });
  });

  it("returns null for empty or non-string inputs", () => {
    assert.equal(parseLocation(""), null);
    assert.equal(parseLocation("   "), null);
    assert.equal(parseLocation(null), null);
  });
});

describe("isScriptedFix", () => {
  it("detects scripted fixes vs judgment fixes", () => {
    assert.equal(isScriptedFix("ion repo fix"), true);
    assert.equal(isScriptedFix("by script"), true);
    assert.equal(isScriptedFix("by judgment (Claude Code)"), false);
    assert.equal(isScriptedFix(""), false);
  });
});

describe("parseScoreJson", () => {
  it("parses score, pillars, and findings", () => {
    const payload = JSON.stringify({
      root: "/repo",
      score: 92,
      pillars: { methods: 100, standards: 85, slimming: null },
      findings: [
        {
          rule: "BARE-EXCEPT",
          title: "No bare except",
          pillar: "standards",
          status: "fail",
          why: "Swallows KeyboardInterrupt",
          source: "https://docs.astral.sh/ruff/rules/bare-except/",
          fix: "ion repo fix",
          regime: "strict",
          detail: "line 12",
          locations: ["src/main.py:12"],
        },
        {
          rule: "REPO-MAP",
          title: "Repo map",
          pillar: "readability",
          status: "pass",
          why: "Saves search",
          source: "https://example.com",
          fix: "by judgment (Claude Code)",
          regime: "review",
          detail: "",
          locations: [],
        },
      ],
    });

    const parsed = parseScoreJson(payload);
    assert.equal(parsed.root, "/repo");
    assert.equal(parsed.score, 92);
    assert.equal(parsed.findings.length, 2);
    assert.equal(parsed.findings[0].fixableByScript, true);
    assert.deepEqual(parsed.findings[0].locations, [
      { file: "src/main.py", line: 12, column: 1 },
    ]);
    assert.equal(parsed.findings[1].fixableByScript, false);
  });
});

describe("parseSarif & mergeFindings", () => {
  it("parses SARIF 2.1.0 results, skips suppressions, and merges without duplicates", () => {
    const sarif = JSON.stringify({
      version: "2.1.0",
      runs: [
        {
          tool: {
            driver: {
              rules: [
                {
                  id: "BARE-EXCEPT",
                  shortDescription: { text: "No bare except" },
                  fullDescription: { text: "Swallows KeyboardInterrupt" },
                  helpUri: "https://docs.astral.sh/ruff/rules/bare-except/",
                },
              ],
            },
          },
          results: [
            {
              ruleId: "BARE-EXCEPT",
              level: "error",
              message: { text: "Bare except here" },
              locations: [
                {
                  physicalLocation: {
                    artifactLocation: { uri: "src/main.py" },
                    region: { startLine: 12, startColumn: 5 },
                  },
                },
              ],
              fixes: [{ description: { text: "Replace with except Exception" } }],
            },
            {
              ruleId: "WAIVED-RULE",
              message: { text: "Suppressed" },
              suppressions: [{ kind: "inSource" }],
            },
          ],
        },
      ],
    });

    const sarifFindings = parseSarif(sarif);
    assert.equal(sarifFindings.length, 1);
    assert.equal(sarifFindings[0].rule, "BARE-EXCEPT");
    assert.equal(sarifFindings[0].fixableByScript, true);
    assert.deepEqual(sarifFindings[0].locations, [
      { file: "src/main.py", line: 12, column: 5 },
    ]);

    const jsonReport = parseScoreJson(
      JSON.stringify({
        root: "/repo",
        score: 90,
        pillars: {},
        findings: [
          {
            rule: "BARE-EXCEPT",
            title: "No bare except",
            status: "fail",
            why: "Swallows KeyboardInterrupt",
            fix: "ion repo fix",
            locations: ["src/main.py:12"],
          },
        ],
      })
    );

    const merged = mergeFindings(jsonReport, sarifFindings);
    assert.equal(merged.findings.length, 1);
    assert.equal(merged.findings[0].locations.length, 2);
    assert.equal(
      merged.findings[0].source,
      "https://docs.astral.sh/ruff/rules/bare-except/"
    );
  });
});

describe("formatting", () => {
  it("formats diagnostic message and status bar", () => {
    const msg = formatDiagnosticMessage({
      title: "No bare except",
      why: "Swallows interrupts",
      detail: "",
    });
    assert.equal(msg, "No bare except — Swallows interrupts");

    const bar = formatStatusBar({
      score: 95,
      pillars: { methods: 100, standards: 90 },
      findings: [
        { rule: "BARE-EXCEPT", title: "No bare except", status: "fail" },
        { rule: "REPO-MAP", title: "Repo map", status: "pass" },
      ],
    });
    assert.equal(bar.text, "ion-repo: 95/100 (1 gap)");
    assert.match(bar.tooltip, /BARE-EXCEPT: No bare except/);
  });
});
