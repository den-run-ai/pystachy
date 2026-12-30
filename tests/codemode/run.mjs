// The code mode acceptance benchmark (tests/codemode/README.md): each snippets/NAME.py, a short
// program as an agent writes one, runs through the code mode package's execute() with its tool
// calls answered from fixtures.json, and must print what CPython printed (snippets/NAME.out,
// recorded by record.sh). rejected.txt names the snippets that code mode does not compile yet.
// wasm/test_package.mjs runs this on the package it builds.
// usage: node tests/codemode/run.mjs PACKAGE_DIR [--no-fallback] [--prefix TEXT]
//   --no-fallback: createCodeMode({ dynamicAnyFallback: false }), the compiler's first error
//   --prefix TEXT: TEXT and a newline before each snippet, such as '# pystachy: dynamic-any'
// Prints a line for each snippet, the count and the snippets in which the compiler's internal
// check warned; exits 1 where the snippets that do not match are not those of rejected.txt
// (with an option: where one runs and prints something else), and where that check warned.
import { readFileSync, readdirSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = fileURLToPath(new URL(".", import.meta.url));

// The names of the snippets that code mode is known to reject, in order
export function expectedRejections() {
  return readFileSync(join(here, "rejected.txt"), "utf8").split("\n")
    .map((line) => line.replace(/#.*/, "").trim()).filter((name) => name !== "").sort();
}

// The tools that answer from fixtures.json: an answer for the payload, else the one for "*"
export function fixtureTools() {
  const fixtures = JSON.parse(readFileSync(join(here, "fixtures.json"), "utf8"));
  return new Map(Object.entries(fixtures).map(([name, answers]) => [name, (payload) => (Object.hasOwn(answers, payload) ? answers[payload] : answers["*"])]));
}

// Run every snippet with codeMode.execute. Resolves to a row for each, in name order:
// { name, verdict, status, error, warnings, findings, ms }, where verdict is "match" (status 0 and
// CPython's output), "differs" (status 0 and other output) or "fails", error is the last line of
// stderr, warnings counts the compiler's retries and findings what its check of the IR it built
// found (PYSTACHY_IRCHECK: a compiler bug to report, whatever the snippet printed).
export async function runSnippets(codeMode, { prefix = "" } = {}) {
  const tools = fixtureTools();
  const rows = [];
  for (const file of readdirSync(join(here, "snippets")).filter((name) => name.endsWith(".py")).sort()) {
    const name = file.slice(0, -3);
    const source = (prefix === "" ? "" : `${prefix}\n`) + readFileSync(join(here, "snippets", file), "utf8");
    const expected = readFileSync(join(here, "snippets", `${name}.out`), "utf8");
    const start = performance.now();
    const result = await codeMode.execute(source, { tools, memoryLimit: 256 << 20 });
    const ms = Math.round(performance.now() - start);
    const lines = (result.warnings ?? "").split("\n"); // (a compile that fails has its retries there too)
    rows.push({
      name, ms, status: result.status,
      verdict: result.status !== 0 ? "fails" : result.stdout === expected ? "match" : "differs",
      error: result.status === 0 ? "" : result.stderr.trimEnd().split("\n").at(-1),
      warnings: lines.filter((line) => line.startsWith("pystachy: warning: retrying with ")).length,
      // (by default what the check finds fails the compile, an error on stderr; a warning with
      // PYSTACHY_IRCHECK=warn in compilerEnv)
      findings: lines.concat((result.stderr ?? "").split("\n"))
        .filter((line) => /^pystachy: (warning|error): internal check failed in /.test(line)).length,
    });
  }
  return rows;
}

if (process.argv[1] !== undefined && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const args = process.argv.slice(2);
  const fallback = !args.includes("--no-fallback");
  const at = args.indexOf("--prefix");
  const prefix = at < 0 ? "" : args[at + 1] ?? "";
  const dirs = args.filter((arg, i) => !arg.startsWith("--") && (at < 0 || i !== at + 1));
  if (dirs.length !== 1) {
    process.stderr.write("usage: node tests/codemode/run.mjs PACKAGE_DIR [--no-fallback] [--prefix TEXT]\n");
    process.exit(2);
  }
  const { createCodeMode } = await import(pathToFileURL(join(resolve(dirs[0]), "index.mjs")).href);
  const codeMode = createCodeMode({ dynamicAnyFallback: fallback });
  await codeMode.warm();
  const rows = await runSnippets(codeMode, { prefix });
  codeMode.close();
  for (const row of rows) {
    process.stdout.write(`${row.verdict.padEnd(7)} ${row.name.padEnd(20)} ${String(row.ms).padStart(5)} ms  ${row.warnings} retries${row.error === "" ? "" : `  ${row.error.slice(0, 160)}`}\n`);
  }
  const matched = rows.filter((row) => row.verdict === "match").length;
  process.stdout.write(`${matched} of ${rows.length} snippets compile and print what CPython prints\n`);
  const found = rows.filter((row) => row.findings > 0).map((row) => row.name);
  if (found.length > 0) process.stdout.write(`the compiler's internal check found bad IR in: ${found.join(", ")}\n`);
  const others = rows.filter((row) => row.verdict !== "match").map((row) => row.name);
  const plain = fallback && prefix === "";
  const wrong = rows.some((row) => row.verdict === "differs") || (plain && JSON.stringify(others) !== JSON.stringify(expectedRejections()));
  if (wrong && plain) process.stderr.write(`expected to reject exactly: ${expectedRejections().join(", ") || "none"}\n`);
  process.exit(wrong || found.length > 0 ? 1 : 0); // (what the check finds is a compiler bug)
}
