"use strict";

const childProcess = require("node:child_process");
const path = require("node:path");

/**
 * Build CLI arguments depending on whether the user configured `ion` or `ion-repo`.
 *
 * @param {string} executable
 * @param {string[]} subcommandArgs
 * @returns {string[]}
 */
function buildArgs(executable, subcommandArgs) {
  const base = path.basename(executable || "ion").toLowerCase();
  if (base === "ion-repo" || base.startsWith("ion-repo.")) {
    return subcommandArgs;
  }
  return ["repo", ...subcommandArgs];
}

/**
 * Execute an ion-repo CLI command in the given workspace directory.
 *
 * @param {string} executable
 * @param {string[]} subcommandArgs
 * @param {string} cwd
 * @param {{ execFile?: typeof childProcess.execFile }} [deps]
 * @returns {Promise<{ stdout: string, stderr: string }>}
 */
function execIon(executable, subcommandArgs, cwd, deps = {}) {
  const execFile = deps.execFile || childProcess.execFile;
  const cmd = executable || "ion";
  const args = buildArgs(cmd, subcommandArgs);

  return new Promise((resolve, reject) => {
    execFile(
      cmd,
      args,
      { cwd, maxBuffer: 10 * 1024 * 1024 },
      (error, stdout, stderr) => {
        if (error) {
          const message = stderr ? `${error.message}\n${stderr}` : error.message;
          reject(new Error(message));
          return;
        }
        resolve({ stdout, stderr });
      }
    );
  });
}

/**
 * Run `ion repo score --json` in `cwd`.
 *
 * @param {string} cwd
 * @param {string} [executable]
 * @param {{ execFile?: typeof childProcess.execFile }} [deps]
 * @returns {Promise<string>}
 */
async function runScoreJson(cwd, executable = "ion", deps = {}) {
  const { stdout } = await execIon(executable, ["score", "--json"], cwd, deps);
  return stdout;
}

/**
 * Run `ion repo fix [--rule <ruleId>]` in `cwd`.
 *
 * @param {string} cwd
 * @param {string | null} [ruleId]
 * @param {string} [executable]
 * @param {{ execFile?: typeof childProcess.execFile }} [deps]
 * @returns {Promise<{ stdout: string, stderr: string }>}
 */
async function runFix(cwd, ruleId = null, executable = "ion", deps = {}) {
  const args = ruleId ? ["fix", "--rule", ruleId] : ["fix"];
  return execIon(executable, args, cwd, deps);
}

module.exports = {
  buildArgs,
  execIon,
  runFix,
  runScoreJson,
};
