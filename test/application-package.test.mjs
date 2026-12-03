import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { test } from "node:test";

const root = new URL("../", import.meta.url);
const packageJson = JSON.parse(readFileSync(new URL("package.json", root)));
const required = ["src/cli.mjs", "src/server.mjs", "src/omp-extension.mjs", "scripts/mcp-server.mjs",
  "themes/registry.json", "themes/cortex-tabs/theme.css", "themes/cortex-tabs/tokens.css", "themes/cortex-tabs/icons.svg"];

test("application pack contains only declared files, even beside local working data", (t) => {
  const fixture = mkdtempSync(join(tmpdir(), "noesis-app-pack-test-"));
  t.after(() => rmSync(fixture, { recursive: true, force: true }));
  const source = join(fixture, "checkout");
  for (const name of ["package.json", ".npmignore", ...packageJson.files, "scripts/pack_application.py"]) {
    mkdirSync(dirname(join(source, name)), { recursive: true });
    cpSync(new URL(name, root), join(source, name));
  }
  for (const name of [".runtime/live/mind.sqlite", ".runtime/session.jsonl", ".noesis/cache.sqlite",
    "docs/design/large-draft.png", "src/local-backup.mjs", "src/local.env",
    "themes/cortex-tabs/work-in-progress.css", "private-key.pem", ".env", ".npmrc", "home-backup.tar.gz"]) {
    mkdirSync(dirname(join(source, name)), { recursive: true });
    writeFileSync(join(source, name), name === ".npmrc" ? "# synthetic local config\n" : "synthetic sentinel only");
  }
  const run = (command, args, cwd = source) => {
    const result = spawnSync(command, args, { cwd, encoding: "utf8", timeout: 20_000 });
    assert.equal(result.status, 0, result.stderr || String(result.error));
    return result.stdout;
  };
  const staged = join(fixture, "staged");
  const raw = join(fixture, "raw");
  mkdirSync(raw);
  run("npm", ["run", "release:pack", "--", "--out-dir", staged]);
  run("npm", ["pack", "--ignore-scripts", "--offline", "--cache", join(fixture, "cache"), "--pack-destination", raw]);
  const expected = ["package.json", ...packageJson.files].map((name) => "package/" + name).sort();
  for (const name of required) assert.ok(expected.includes("package/" + name), name);
  for (const output of [staged, raw]) {
    const artifact = join(output, `noesis-${packageJson.version}.tgz`);
    assert.deepEqual(run("tar", ["-tzf", artifact]).trim().split("\n").sort(), expected);
  }

  const duplicate = spawnSync("npm", ["run", "release:pack", "--", "--out-dir", staged], { cwd: source, encoding: "utf8" });
  assert.notEqual(duplicate.status, 0);
  const css = join(source, "themes/cortex-tabs/theme.css");
  rmSync(css);
  symlinkSync(join(source, ".env"), css);
  const unsafe = spawnSync("npm", ["run", "release:pack", "--", "--out-dir", join(fixture, "unsafe")], { cwd: source, encoding: "utf8" });
  assert.notEqual(unsafe.status, 0);
  assert.match(unsafe.stderr, /symlink not allowed/);
});
