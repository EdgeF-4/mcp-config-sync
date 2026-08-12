# mcp-config-sync

mcp-config-sync is a local CLI for developers and platform teams that configure
the same MCP servers in several supported clients. It validates one canonical
JSON document, compiles each client-specific shape, and checks generated files
for drift, replacing repeated hand edits with one reviewable source and explicit
warnings when a target cannot represent a field.

Keep one canonical MCP server config and generate the client-specific files from
it. Write your servers down once, then produce a correct config for Claude
Desktop and the other clients listed below. It also writes a lossless generic
interchange file, without making assumptions about unlisted clients.

It also works the other way: import an existing client file back into the
canonical shape, move a setup straight from one client to another, and merge a
shared config with your own.

![License: MIT](https://img.shields.io/badge/license-MIT-blue)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![Runtime dependencies: none](https://img.shields.io/badge/runtime%20dependencies-none-brightgreen)

[Install and generate all client files](#install)

## Who it is for

This is for developers and platform teams that use the same MCP servers in
several supported clients. It replaces repeated hand edits with one validated
source file, explicit conversion warnings, and reproducible generated configs.

## The configuration drift problem

Client files use similar but incompatible keys, paths, and server shapes:

- The top-level key is `mcpServers` in Claude Desktop, Cursor, and Windsurf, but
  `servers` in VS Code and `context_servers` in Zed.
- A remote server's address is `url` in most clients but `serverUrl` in Windsurf.
- VS Code labels every server with an explicit `type`; Claude Desktop has no
  `type` field at all; other clients infer transport from `command` or `url`.
- Some clients run remote servers, some run local processes only. A field one
  client respects (`cwd`) is dropped by another.

Those differences are easy to miss in copied JSON. This tool validates the
canonical shape first and names any field that a target must drop.

## How it works

You keep one canonical document (`config.json`). It lists every MCP server you
run. Every client file is generated from it, and every converter works in both
directions: `sync` writes left to right, `import` reads right to left.

```mermaid
flowchart LR
    canonical["config.json<br>the canonical config<br>(the only file you edit)"]
    canonical <--> cd["Claude Desktop<br>claude_desktop_config.json"]
    canonical <--> vs["VS Code<br>.vscode/mcp.json"]
    canonical <--> cu["Cursor<br>.cursor/mcp.json"]
    canonical <--> ws["Windsurf<br>~/.codeium/windsurf/mcp_config.json"]
    canonical <--> zd["Zed<br>settings.json (context_servers)"]
    canonical <--> gn["generic<br>mcpServers.json"]
```

Two more operations build on the same converters, so you are never stuck
retyping a setup you already have. `transfer` moves a setup from one client to
another through the canonical shape, refusing to write anything if the middle
step does not validate. `merge` combines several canonical sources into one.

```mermaid
flowchart LR
    src["a file you already have<br>(say .cursor/mcp.json)"] -->|transfer| mid["canonical shape<br>validated in memory"] -->|transfer| dst["another client's file<br>(say Zed settings.json)"]
    team["team.json"] -->|merge| out["config.json"]
    personal["personal.json"] -->|merge| out
```

The canonical document is the only file you edit. Generated files can always be
recreated by running `sync` again.

## Supported clients

| Client         | File                         | Top-level key     | Remote field | Runs remote servers | Keeps `cwd` |
| -------------- | ---------------------------- | ----------------- | ------------ | ------------------- | ----------- |
| Claude Desktop | `claude_desktop_config.json` | `mcpServers`      | none         | no                  | no          |
| VS Code        | `mcp.json`                   | `servers`         | `url`        | yes (http, sse)     | yes         |
| Cursor         | `mcp.json`                   | `mcpServers`      | `url`        | yes (http, sse)     | no          |
| Windsurf       | `mcp_config.json`            | `mcpServers`      | `serverUrl`  | yes (http, sse)     | no          |
| Zed            | `settings.json`              | `context_servers` | `url`        | yes                 | no          |
| Generic        | `mcpServers.json`            | `mcpServers`      | `url`        | yes (http, sse)     | yes         |

Every column in that table is a place a hand-copied value goes wrong. The
generic target keeps every field, including the transport `type` and `cwd`, so
it round-trips through this tool without loss. Treat it as an interchange file;
check an unlisted client's documentation before using it directly.

## Why this beats editing each file by hand

- **Validate once.** A typo, an unknown field, a remote server with no URL, or a
  `type` that is not one of `stdio`, `http`, `sse` is reported with the exact
  path to the problem (for example `servers.filesystem.command`) before any
  client file is written.
- **No silent drops.** When a target cannot represent a server (Claude Desktop
  uses local servers in its file config) or a field (Cursor and Windsurf have no
  working directory), it is skipped or dropped with a warning that names what was lost,
  instead of vanishing quietly the way a hand edit does.
- **One source to manage.** Secret values or client-native variable references
  start in the canonical file. Generated files can contain copied secret values,
  so file outputs are owner-only on POSIX and must remain untracked.
- **Adopt and move setups.** `import` pulls an existing client file into the
  canonical shape, and `transfer` moves a setup from one client to another in a
  single step. Switching editors does not mean retyping your servers.
- **Combine sources.** `merge` turns a shared team config plus your personal one
  into a single canonical file, and stops you if both define the same server name
  with different values.

## The canonical config

A canonical document has a `version` and a map of named `servers`. A server is
either local (`stdio`) or remote (`http` or `sse`).

```json
{
  "version": "1",
  "servers": {
    "filesystem": {
      "type": "stdio",
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-filesystem", "."],
      "env": { "LOG_LEVEL": "info" }
    },
    "company-api": {
      "type": "http",
      "url": "https://mcp.example.com/v1",
      "headers": { "Authorization": "Bearer REPLACE_WITH_YOUR_TOKEN" }
    }
  }
}
```

Fields:

- `version` (required): schema version, currently `"1"`.
- `servers` (required): map of server name to definition. Names match
  `[A-Za-z0-9_.-]+`.
- `type` (required): `stdio`, `http`, or `sse`.
- For `stdio`: `command` (required), plus optional `args`, `env`, `cwd`.
- For `http` and `sse`: `url` (required), plus optional `headers`.

See `config.example.json` for a fuller starting point.

## Install

```bash
git clone https://github.com/EdgeF-4/mcp-config-sync.git
cd mcp-config-sync
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -e .
```

That installs the `mcp-config-sync` command in an isolated environment. To run
straight from the repo without installing, prefix the module command with the
source directory:

```bash
PYTHONPATH=src python3 -m mcp_config_sync --help
```

There are no runtime dependencies; the application uses the standard library.

## Quick start

```bash
cp config.example.json config.json
chmod 600 config.json          # the canonical file holds your tokens
# edit config.json: add your servers and real tokens

mcp-config-sync validate                       # check the file
mcp-config-sync convert --client vscode --out client-config.json
mcp-config-sync sync --out-dir generated       # write every client's config
mcp-config-sync check --out-dir generated      # prove those files are current
```

## Run it with Docker

If you would rather not install anything, build the image once and run the tool
against whatever directory you mount:

```bash
docker build -t mcp-config-sync .

docker run --rm -v "$PWD:/work" mcp-config-sync validate
docker run --rm -v "$PWD:/work" mcp-config-sync sync --out-dir generated
docker run --rm -v "$PWD:/work" mcp-config-sync list-clients
```

The image contains the Python runtime and this tool. Your `config.json` stays on
your machine and is read through the mount, so tokens are never baked into a layer
(`.dockerignore` keeps it out of the build context too). On Linux, add
`--user "$(id -u):$(id -g)"` so the files `sync` writes are owned by you rather
than root.

## Commands

All commands that read the canonical file take `--config` (default
`config.json`).

### validate

Read the canonical config and report every problem it finds at once, each with a
dotted path to the exact spot.

```bash
mcp-config-sync validate
mcp-config-sync validate --config config.json
```

```
config.json is not valid:
  servers.filesystem.command: add the executable command for this stdio server
  servers.company-api.url: add an http:// or https:// scheme
```

### convert

Generate one client's config. Prints to standard output, or writes a file with
`--out`. Anything the client cannot represent is reported as a warning.

```bash
mcp-config-sync convert --client claude-desktop
mcp-config-sync convert --client vscode --out .vscode/mcp.json
```

### sync

Write every client's config under `--out-dir` (default `generated`), one folder per
client. Pass `--client` one or more times to limit which ones.

```bash
mcp-config-sync sync --out-dir generated
mcp-config-sync sync --client cursor --client zed --out-dir generated
```

```
wrote generated/claude-desktop/claude_desktop_config.json
wrote generated/cursor/mcp.json
wrote generated/generic/mcpServers.json
wrote generated/vscode/mcp.json
wrote generated/windsurf/mcp_config.json
wrote generated/zed/settings.json
```

Writes are staged beside their destination and replaced atomically. If a write
fails, the last good version of that particular file remains intact. A batch can
still stop after earlier targets were updated; the error reports how many were
written and tells you to fix the path and rerun the same idempotent command.

### check

Compare the expected generated files with an output directory without changing
anything. Exit status is `0` only when every selected file has current content
and owner-only permissions on POSIX. Missing, stale, and unsafe files each print
the exact repair command.

```bash
mcp-config-sync check --out-dir generated
mcp-config-sync check --client generic --client vscode --out-dir generated
```

### import

Read a client's own file back into the canonical shape, so you can adopt a setup
you already have instead of retyping it. Prints the canonical config, or writes
it with `--out`.

```bash
mcp-config-sync import --client cursor --in ~/.cursor/mcp.json
mcp-config-sync import --client claude-desktop \
  --in "~/Library/Application Support/Claude/claude_desktop_config.json" \
  --out config.json
```

When a source file does not state a remote server's transport, `http` is assumed
and a warning says so, so you can correct it if it should be `sse`.

### transfer

Move a setup straight from one client's file to another, through the canonical
shape, in a single step. Warnings from both the import and the export are shown
together.

```bash
mcp-config-sync transfer --from cursor --to zed --in ~/.cursor/mcp.json
mcp-config-sync transfer --from claude-desktop --to vscode \
  --in claude_desktop_config.json --out .vscode/mcp.json
```

### merge

Combine several canonical configs into one, in the order given. This is how a
shared team config and your personal one become a single source of truth. If two
sources name the same server, the default is to stop and list the clashes; pass
`--on-conflict first` or `--on-conflict last` to pick a winner.

```bash
mcp-config-sync merge team.json personal.json --out config.json
mcp-config-sync merge base.json overrides.json --on-conflict last
```

### list-clients

Show the registered clients and where each expects its file.

```bash
mcp-config-sync list-clients
```

## Secrets and file permissions

The canonical file can hold tokens inside `env` and `headers`. Generated client
files can contain copies of the same values. Because of that:

- `config.json` is gitignored. Commit `config.example.json` instead, with
  placeholder values.
- Keep it private with `chmod 600 config.json`. The tool warns you whenever it
  reads a config that other users can read, and reminds you to lock down any
  canonical file it writes.
- Files written by `convert`, `sync`, `import`, `transfer`, and `merge` are
  created with mode `600` on POSIX. Keep generated directories out of version
  control even with that protection.
- `convert` without `--out` prints the generated JSON. Do not use that form in a
  terminal or log collector when the config contains secret values.
- The tool does not resolve environment variables. A literal variable reference
  is passed through only when the target client supports that syntax.

## Boundaries and who should not use it

- It does not discover running servers, start them, or test whether their
  commands and URLs are reachable. It validates document structure only.
- It does not write into live application settings. `sync` writes a reviewable
  output directory; you decide when and how to deploy those files.
- It does not fetch secrets from a vault or resolve environment variables.
  Values are copied literally when the target format can represent them.
- It does not preserve client-specific fields outside the documented canonical
  schema. Known losses produce warnings, but unmodeled extensions are outside
  the contract, so compare the source when it contains custom fields.
- It does not resolve concurrent edits or merge JSON structurally beyond named
  canonical servers. A duplicate server name needs an explicit conflict policy.
- Do not use it if one client is your only source of truth, if you need a
  background watcher, or if a general dotfile manager already owns deployment.

Install the exact test tools from `pyproject.toml`, then run focused boundary
tests directly:

```bash
python3 -m pip install -e ".[dev]"
python3 -m pytest -q \
  tests/test_transfer.py::test_transfer_raises_when_source_is_unusable \
  tests/test_generic.py::test_full_round_trip_is_lossless \
  tests/test_validate.py::test_collects_multiple_issues_at_once
```

## Design decision: compiler, not dotfile manager

The deliberate choice is to compile one small, strict schema into known client
formats and stop at an output directory. The obvious alternative is a general
dotfile synchronizer that discovers files, templates host profiles, manages
secrets, and writes directly into application settings. That alternative has a
larger blast radius and can hide lossy format conversion inside deployment.

The cost of this choice is manual deployment and no profiles, watcher, vault
integration, or arbitrary JSON merge. In return, conversion is deterministic,
has no runtime dependencies, names every known loss, and can be checked without
writing. This narrow boundary is why the tool is a compiler rather than another
machine bootstrapper.

The tests exercise the stated tradeoff:

```bash
python3 -m pytest -q \
  tests/test_generic.py::test_full_round_trip_is_lossless \
  tests/test_cli.py::test_check_reports_missing_then_current_output \
  tests/test_cli.py::test_atomic_write_preserves_previous_file_when_replace_fails
```

## Troubleshooting and failure drills

These drills are safe to run in a checkout. Each shows the emitted error, its
cause, and the recovery command.

### The canonical file is missing

```bash
mcp-config-sync validate --config missing.json
```

Error: `file not found: missing.json`. Cause: the path is wrong or the canonical
file has not been created. Fix:

```bash
cp config.example.json missing.json
chmod 600 missing.json
mcp-config-sync validate --config missing.json
```

### The file is malformed JSON

```bash
printf '{"version":' > broken.json
mcp-config-sync validate --config broken.json
```

Error: `file is not valid JSON`, with a line and column. Cause: an incomplete
edit or JSON syntax error. Replace it with valid JSON, then retry:

```bash
cp config.example.json broken.json
chmod 600 broken.json
mcp-config-sync validate --config broken.json
```

### Two sources define the same server

```bash
cp config.example.json first.json
cp config.example.json second.json
mcp-config-sync merge first.json second.json
```

Error: `server names defined by more than one source`. Cause: the default policy
refuses to guess which source wins. Review both files, then choose explicitly:

```bash
mcp-config-sync merge first.json second.json --on-conflict first
# or use --on-conflict last after reviewing the later source
```

### A sync stops after writing some targets

```bash
FAILURE_DIR="$(mktemp -d)"
mkdir -p "$FAILURE_DIR/out/vscode/mcp.json"
mcp-config-sync sync --client generic --client vscode \
  --config config.example.json --out-dir "$FAILURE_DIR/out"
```

Error: `cannot write`, followed by the count already written. Cause: the target
path is occupied by a directory. Move it aside and rerun the same command;
atomic replacement keeps any previous file intact:

```bash
mv "$FAILURE_DIR/out/vscode/mcp.json" "$FAILURE_DIR/wrong-path"
mcp-config-sync sync --client generic --client vscode \
  --config config.example.json --out-dir "$FAILURE_DIR/out"
```

## Dependency policy

The application has no runtime packages outside Python's standard library.
Build and test tools are exact pins in `pyproject.toml`: setuptools `84.0.0`,
build `1.5.0`, and pytest `9.1.1`. Those were the current releases verified on
10 August 2026, so no dependency is held back. The container uses the current
Python 3.12 slim image by immutable digest and pip `26.2.1` in its build stage.
The final image contains the runtime and application only; it removes pip and
its vendored build libraries because configuration conversion does not need a
package installer at runtime. The optional audit command installs the current
pip-audit `2.10.1` release explicitly rather than floating to a future version.

Prove the runtime image omits the installer:

```bash
docker run --rm --entrypoint python mcp-config-sync -c \
  "import importlib.util; assert importlib.util.find_spec('pip') is None"
```

Verify the declared dependency set and audit it with:

```bash
python3 -m pip install "pip-audit==2.10.1"
python3 - <<'PY'
from importlib.metadata import requires

declared = requires("mcp-config-sync") or []
print([item for item in declared if "extra ==" not in item])
PY
pip-audit .
PURELIB="$(python3 -c 'import sysconfig; print(sysconfig.get_paths()[\"purelib\"])')"
pip-audit --path "$PURELIB"
```

## Verify a checkout

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -e ".[dev]"
python3 -m pytest -q
python3 -m build --no-isolation
```

## Project layout

```
src/mcp_config_sync/
  schema.py        the canonical shape, in one place
  validate.py      collects every problem, never raises on bad input
  canonical.py     load the file and check its permissions
  converters/      one module per client, each works in both directions
  operations.py    transfer (round-trip) and merge
  registry.py      where clients register
  cli.py           validate, convert, sync, check, import, transfer, merge,
                   and list-clients
tests/             the test suite
config.example.json
Dockerfile         a Python container for the CLI
```

## Adding a client

Each converter is one small module under `converters/` that subclasses
`Converter`: set `client_id`, `display_name`, and `output_filename`, implement
`convert` (canonical to client) and `to_canonical` (client back to canonical),
then register the class in `registry.py`. The shared canonical shape and
validator reduce format drift between converters. Shared import inference for
`mcpServers`-style files lives in
`converters/_helpers.py`.

## Roadmap

- Externalize secrets through VS Code `inputs` and Cursor `${env:...}` so the
  generated files can ship without tokens inlined.
- More clients as their config formats stabilize.

## License

MIT. See [LICENSE](LICENSE).
