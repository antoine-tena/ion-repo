"use strict";

/**
 * Pure parsers and formatters for `ion repo score --json` and SARIF 2.1.0 outputs.
 * Contains no scoring or rule logic of its own.
 */

/**
 * Parse a location string such as `"src/app.py:42"`, `"src/app.py:42:5"`,
 * `"src/app.py"`, or `"C:\\repo\\app.py:10"` into a normalized object.
 *
 * @param {string} raw
 * @returns {{ file: string, line: number, column: number } | null}
 */
function parseLocation(raw) {
  if (typeof raw !== "string") {
    return null;
  }
  const trimmed = raw.trim();
  if (!trimmed) {
    return null;
  }

  // Match optional :line or :line:column suffix, preserving Windows drive letters (e.g. C:\...)
  const match = trimmed.match(/^(.*?):(\d+)(?::(\d+))?$/);
  if (match && match[1]) {
    const file = stripFileScheme(match[1]);
    const line = Math.max(1, Number.parseInt(match[2], 10));
    const column = match[3] ? Math.max(1, Number.parseInt(match[3], 10)) : 1;
    return { file, line, column };
  }

  return { file: stripFileScheme(trimmed), line: 1, column: 1 };
}

/**
 * Strip a leading `file://` URI scheme if present.
 *
 * @param {string} uriOrPath
 * @returns {string}
 */
function stripFileScheme(uriOrPath) {
  if (uriOrPath.startsWith("file://")) {
    try {
      const url = new URL(uriOrPath);
      return decodeURIComponent(url.pathname);
    } catch {
      return uriOrPath.slice("file://".length);
    }
  }
  return uriOrPath;
}

/**
 * Determine whether a finding's `fix` field indicates a scripted fix.
 *
 * @param {unknown} fixValue
 * @returns {boolean}
 */
function isScriptedFix(fixValue) {
  if (typeof fixValue !== "string") {
    return false;
  }
  const normalized = fixValue.trim().toLowerCase();
  return normalized === "ion repo fix" || normalized.startsWith("by script");
}

/**
 * Parse `ion repo score --json` output into a normalized report.
 *
 * @param {string} jsonText
 * @returns {{
 *   root: string,
 *   score: number | null,
 *   pillars: Record<string, number | null>,
 *   findings: Array<{
 *     rule: string,
 *     title: string,
 *     pillar: string,
 *     status: string,
 *     why: string,
 *     source: string,
 *     fix: string,
 *     fixableByScript: boolean,
 *     regime: string,
 *     detail: string,
 *     locations: Array<{ file: string, line: number, column: number }>
 *   }>
 * }}
 */
function parseScoreJson(jsonText) {
  const data = JSON.parse(jsonText);
  if (!data || typeof data !== "object") {
    throw new Error("Invalid ion repo score --json payload: expected an object.");
  }

  const rawFindings = Array.isArray(data.findings) ? data.findings : [];
  const findings = rawFindings.map((item) => {
    const rawLocations = Array.isArray(item.locations) ? item.locations : [];
    const locations = rawLocations
      .map(parseLocation)
      .filter((loc) => loc !== null);
    const fix = typeof item.fix === "string" ? item.fix : "";

    return {
      rule: typeof item.rule === "string" ? item.rule : "",
      title: typeof item.title === "string" ? item.title : "",
      pillar: typeof item.pillar === "string" ? item.pillar : "",
      status: typeof item.status === "string" ? item.status : "",
      why: typeof item.why === "string" ? item.why : "",
      source: typeof item.source === "string" ? item.source : "",
      fix,
      fixableByScript: isScriptedFix(fix),
      regime: typeof item.regime === "string" ? item.regime : "",
      detail: typeof item.detail === "string" ? item.detail : "",
      locations,
    };
  });

  return {
    root: typeof data.root === "string" ? data.root : "",
    score: typeof data.score === "number" ? data.score : null,
    pillars: data.pillars && typeof data.pillars === "object" ? data.pillars : {},
    findings,
  };
}

/**
 * Parse a SARIF 2.1.0 document into normalized failing findings.
 * Suppressed results (`suppressions` non-empty) are skipped.
 *
 * @param {string} sarifText
 * @returns {Array<{
 *   rule: string,
 *   title: string,
 *   pillar: string,
 *   status: string,
 *   why: string,
 *   source: string,
 *   fix: string,
 *   fixableByScript: boolean,
 *   regime: string,
 *   detail: string,
 *   locations: Array<{ file: string, line: number, column: number }>
 * }>}
 */
function parseSarif(sarifText) {
  const doc = JSON.parse(sarifText);
  if (!doc || !Array.isArray(doc.runs)) {
    throw new Error("Invalid SARIF payload: missing runs array.");
  }

  const results = [];
  for (const run of doc.runs) {
    const rulesById = new Map();
    const driverRules = run?.tool?.driver?.rules;
    if (Array.isArray(driverRules)) {
      for (const rule of driverRules) {
        if (rule && typeof rule.id === "string") {
          rulesById.set(rule.id, rule);
        }
      }
    }

    const runResults = Array.isArray(run?.results) ? run.results : [];
    for (const res of runResults) {
      if (!res || (Array.isArray(res.suppressions) && res.suppressions.length > 0)) {
        continue;
      }

      const ruleId = typeof res.ruleId === "string" ? res.ruleId : "";
      const ruleMeta = rulesById.get(ruleId) || {};
      const title =
        ruleMeta?.shortDescription?.text ||
        res?.message?.text ||
        ruleId;
      const why =
        ruleMeta?.fullDescription?.text ||
        ruleMeta?.help?.text ||
        res?.message?.text ||
        "";
      const source = typeof ruleMeta?.helpUri === "string" ? ruleMeta.helpUri : "";
      const hasFixes = Array.isArray(res.fixes) && res.fixes.length > 0;

      const locations = [];
      for (const loc of Array.isArray(res.locations) ? res.locations : []) {
        const phys = loc?.physicalLocation;
        const uri = phys?.artifactLocation?.uri;
        if (typeof uri === "string" && uri.trim()) {
          const region = phys?.region || {};
          locations.push({
            file: stripFileScheme(uri.trim()),
            line: typeof region.startLine === "number" ? Math.max(1, region.startLine) : 1,
            column: typeof region.startColumn === "number" ? Math.max(1, region.startColumn) : 1,
          });
        }
      }

      results.push({
        rule: ruleId,
        title,
        pillar: "",
        status: "fail",
        why,
        source,
        fix: hasFixes ? "ion repo fix" : "",
        fixableByScript: hasFixes,
        regime: res.level === "error" ? "strict" : "ratchet",
        detail: typeof res?.message?.text === "string" ? res.message.text : "",
        locations,
      });
    }
  }

  return results;
}

/**
 * Merge SARIF findings into a parsed `--json` report without duplicating rules.
 * Enriches existing failing findings with SARIF locations/source if missing,
 * and appends any SARIF-only findings.
 *
 * @param {ReturnType<typeof parseScoreJson>} report
 * @param {ReturnType<typeof parseSarif>} sarifFindings
 * @returns {ReturnType<typeof parseScoreJson>}
 */
function mergeFindings(report, sarifFindings) {
  if (!Array.isArray(sarifFindings) || sarifFindings.length === 0) {
    return report;
  }

  const byRule = new Map();
  const merged = report.findings.map((f) => {
    const copy = { ...f, locations: [...f.locations] };
    if (copy.rule) {
      byRule.set(copy.rule, copy);
    }
    return copy;
  });

  for (const sf of sarifFindings) {
    const existing = byRule.get(sf.rule);
    if (existing) {
      const seen = new Set(
        existing.locations.map((l) => `${l.file}:${l.line}:${l.column}`)
      );
      for (const loc of sf.locations) {
        const key = `${loc.file}:${loc.line}:${loc.column}`;
        if (!seen.has(key)) {
          existing.locations.push(loc);
          seen.add(key);
        }
      }
      if (!existing.source && sf.source) {
        existing.source = sf.source;
      }
      if (!existing.why && sf.why) {
        existing.why = sf.why;
      }
      if (!existing.fixableByScript && sf.fixableByScript) {
        existing.fixableByScript = true;
      }
    } else {
      merged.push(sf);
    }
  }

  return { ...report, findings: merged };
}

/**
 * Format a concise diagnostic message for a finding.
 *
 * @param {{ title: string, why: string, detail: string }} finding
 * @returns {string}
 */
function formatDiagnosticMessage(finding) {
  const parts = [];
  if (finding.title) {
    parts.push(finding.title);
  }
  if (finding.why) {
    parts.push(finding.why);
  }
  if (finding.detail) {
    parts.push(finding.detail);
  }
  return parts.join(" — ");
}

/**
 * Format status bar text and tooltip from a parsed report.
 *
 * @param {ReturnType<typeof parseScoreJson>} report
 * @returns {{ text: string, tooltip: string }}
 */
function formatStatusBar(report) {
  const gaps = report.findings.filter((f) => f.status === "fail");
  const scoreLabel = report.score === null ? "—" : `${report.score}/100`;
  const gapSuffix = gaps.length > 0 ? ` (${gaps.length} gap${gaps.length === 1 ? "" : "s"})` : "";
  const text = `ion-repo: ${scoreLabel}${gapSuffix}`;

  const lines = [`ion-repo score: ${scoreLabel}`];
  for (const [pillar, value] of Object.entries(report.pillars)) {
    if (value !== null && value !== undefined) {
      lines.push(`• ${pillar}: ${value}/100`);
    }
  }
  if (gaps.length > 0) {
    lines.push("", `Open gaps: ${gaps.length}`);
    for (const gap of gaps.slice(0, 5)) {
      lines.push(`- ${gap.rule}: ${gap.title}`);
    }
    if (gaps.length > 5) {
      lines.push(`… and ${gaps.length - 5} more`);
    }
  }
  lines.push("", "Click to refresh");

  return { text, tooltip: lines.join("\n") };
}

module.exports = {
  formatDiagnosticMessage,
  formatStatusBar,
  isScriptedFix,
  mergeFindings,
  parseLocation,
  parseSarif,
  parseScoreJson,
};
