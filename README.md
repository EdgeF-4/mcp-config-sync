# mcp-config-sync

Keep one canonical MCP server config and generate the client-specific files from
it. Write your servers down once, then produce a valid config for Claude
Desktop, VS Code, and other clients without copying JSON by hand.

> Status: early. The canonical schema, validation, and the Claude Desktop and
> VS Code converters are in place. More clients are on the roadmap below.

## Why I built this

I kept the same handful of MCP servers configured in more than one tool. Every
client wants a slightly different file in a slightly different place, so each
time I added or rotated a server I edited two or three JSON files and usually got
one of them wrong. I wanted a single source of truth that I could validate once
and project out to every client. That is all this does, and it tries to do it
well: clear errors, no surprises, and no secrets in places they should not be.

## How it works

You keep one canonical document (`config.json`). It lists every MCP server you
run. Each client then gets generated from it:

```
                         +-- claude_desktop_config.json
config.json  --> sync -->|
(canonical)              +-- .vscode/mcp.json
```

The canonical document is the only file you edit. The generated files are
disposable: delete them and run `sync` again.

## Supported clients

| Client         | Status   | Output file                  |
| -------------- | -------- | ---------------------------- |
| Claude Desktop | ready    | `claude_desktop_config.json` |
| VS Code        | ready    | `mcp.json`                   |
| Cursor         | planned  |                              |

Claude Desktop and VS Code were chosen first because they sit at the two ends of
the format range. Claude Desktop runs local servers only and has no `type`
field; VS Code names every transport with an explicit `type` and supports remote
servers. Covering both exercises the whole conversion surface.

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
git clone <your-fork-url> mcp-config-sync
cd mcp-config-sync
pip install -e .
```

That installs the `mcp-config-sync` command. If you would rather not install,
run it as a module from the repo root with `python -m mcp_config_sync ...`.

## Quick start

```bash
cp config.example.json config.json
chmod 600 config.json          # the canonical file holds your tokens
# edit config.json: add your servers and real tokens

mcp-config-sync validate                       # check the file
mcp-config-sync convert --client vscode        # print one client's config
mcp-config-sync sync --out-dir dist            # write every client's config
```

## Commands

- `validate` reads the canonical config and reports every problem it finds, with
  a dotted path to each one (for example `servers.filesystem.command`).
- `convert --client <id>` prints one client's config, or writes it with `--out`.
- `sync` writes every client's config under `--out-dir` (default `dist`), one
  folder per client.
- `list-clients` lists the registered clients and where each expects its file.

All of them take `--config` (default `config.json`).

## Secrets and file permissions

The canonical file doubles as where your tokens live, inside `env` and
`headers`. Because of that:

- `config.json` is gitignored. Commit `config.example.json` instead, with
  placeholder values.
- Keep it private with `chmod 600 config.json`. The tool warns you if the file
  is readable by other users.
- Tokens stay in this one file. There is no `.env` and nothing is read from the
  environment.

## Project layout

```
src/mcp_config_sync/
  schema.py        the canonical shape, in one place
  validate.py      collects every problem, never raises on bad input
  canonical.py     load the file and check its permissions
  converters/      one module per client
  registry.py      where clients register
  cli.py           validate, convert, sync, list-clients
tests/             the test suite
config.example.json
```

## Roadmap

- A Cursor converter (close to Claude Desktop, so it lands next).
- Reading client files back into the canonical shape, to import an existing
  setup.
- Externalizing secrets through VS Code `inputs` so generated files can ship
  without tokens in them.

## License

MIT. See [LICENSE](LICENSE).
