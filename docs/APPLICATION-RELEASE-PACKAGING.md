# Application release packaging

Build from a reviewed, clean release checkout with Node 24 and Python 3.11+
using a fresh output directory outside the checkout:

```sh
npm ci --ignore-scripts
npm run release:check
out="$(mktemp -d)"
npm run release:pack -- --out-dir "$out"
```

Upload only the application archive printed by the guarded command and record
its SHA-256. Do not substitute an archive from a working or deployment tree.
The guard stages the literal file list in `package.json` (plus the manifest
itself), checks every archived member and its bytes, and refuses to overwrite
an existing package. Runtime state, backups, credentials, logs, and design
workspace exports do not belong in this archive. Update the file list when a
new runtime dependency is added to the source tree. Build separate theme and
bootstrap archives through their own release processes.

Before publishing, install the application TGZ with lifecycle scripts disabled
into a disposable prefix with no prior runtime data. Start from the installed
package directory on loopback with a fresh data directory. Check `/healthz`,
Observatory and its local Cortex Tabs styles, and the MCP launcher. Compare the
uploaded digest with the verified candidate; an installation or publication is
not inferred from a successful package build.
