"""Command line entry point.

Subcommands:

* ``validate``     check the canonical config and report every problem.
* ``convert``      print or write one client's config.
* ``sync``         write every client's config into an output directory.
* ``import``       read a client's own file back into the canonical shape.
* ``transfer``     move a setup straight from one client's file to another.
* ``merge``        combine several canonical configs into one.
* ``list-clients`` show the registered clients.

The canonical file defaults to ``config.json`` in the current directory, which
is the gitignored, ``chmod 600`` file that holds your tokens.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from .canonical import ConfigError, load_canonical, permission_warnings
from .operations import MergeConflictError, TransferError, merge, transfer
from .registry import UnknownClientError, available_clients, get_converter
from .validate import validate_canonical

DEFAULT_CONFIG = "config.json"


def main(argv=None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "handler", None):
        parser.print_help()
        return 1
    return args.handler(args)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mcp-config-sync",
        description="Keep one canonical MCP config and generate client files from it.",
    )
    subparsers = parser.add_subparsers(dest="command")

    validate_parser = subparsers.add_parser(
        "validate", help="check the canonical config"
    )
    _add_config_arg(validate_parser)
    validate_parser.set_defaults(handler=_cmd_validate)

    convert_parser = subparsers.add_parser(
        "convert", help="generate one client's config"
    )
    _add_config_arg(convert_parser)
    convert_parser.add_argument(
        "--client", required=True, help="target client id (see list-clients)"
    )
    convert_parser.add_argument(
        "--out", help="write to this file instead of standard output"
    )
    convert_parser.set_defaults(handler=_cmd_convert)

    sync_parser = subparsers.add_parser(
        "sync", help="write every client's config into a directory"
    )
    _add_config_arg(sync_parser)
    sync_parser.add_argument(
        "--out-dir", default="dist", help="output directory (default: dist)"
    )
    sync_parser.add_argument(
        "--client",
        action="append",
        dest="clients",
        help="limit to this client id; may be repeated",
    )
    sync_parser.set_defaults(handler=_cmd_sync)

    import_parser = subparsers.add_parser(
        "import", help="read a client's own config back into the canonical shape"
    )
    import_parser.add_argument(
        "--client", required=True, help="client id the input file belongs to"
    )
    import_parser.add_argument(
        "--in", dest="infile", required=True, help="the client config file to read"
    )
    import_parser.add_argument(
        "--out", help="write the canonical config here instead of standard output"
    )
    import_parser.set_defaults(handler=_cmd_import)

    transfer_parser = subparsers.add_parser(
        "transfer", help="convert one client's file straight into another's"
    )
    transfer_parser.add_argument(
        "--from", dest="source", required=True, help="client id of the input file"
    )
    transfer_parser.add_argument(
        "--to", dest="target", required=True, help="client id to generate"
    )
    transfer_parser.add_argument(
        "--in", dest="infile", required=True, help="the source client config file"
    )
    transfer_parser.add_argument(
        "--out", help="write to this file instead of standard output"
    )
    transfer_parser.set_defaults(handler=_cmd_transfer)

    merge_parser = subparsers.add_parser(
        "merge", help="combine several canonical configs into one"
    )
    merge_parser.add_argument(
        "sources", nargs="+", help="canonical config files to merge, in order"
    )
    merge_parser.add_argument(
        "--out", help="write the merged config here instead of standard output"
    )
    merge_parser.add_argument(
        "--on-conflict",
        choices=("error", "first", "last"),
        default="error",
        help="what to do when two sources define the same server name "
        "(default: error)",
    )
    merge_parser.set_defaults(handler=_cmd_merge)

    list_parser = subparsers.add_parser(
        "list-clients", help="show the registered clients"
    )
    list_parser.set_defaults(handler=_cmd_list_clients)

    return parser


def _add_config_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--config",
        default=DEFAULT_CONFIG,
        help=f"path to the canonical config (default: {DEFAULT_CONFIG})",
    )


def _load_and_validate(path: str) -> dict:
    """Load the config, warn about file permissions, and stop on validation errors."""

    config = load_canonical(path)
    for warning in permission_warnings(path):
        print(f"warning: {warning}", file=sys.stderr)

    issues = validate_canonical(config)
    if issues:
        print(f"{path} is not valid:", file=sys.stderr)
        for issue in issues:
            print(f"  {issue}", file=sys.stderr)
        raise _ExitError(1)
    return config


class _ExitError(Exception):
    def __init__(self, code: int):
        self.code = code


def _cmd_validate(args) -> int:
    try:
        _load_and_validate(args.config)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except _ExitError as exc:
        return exc.code
    print(f"{args.config} is valid.")
    return 0


def _cmd_convert(args) -> int:
    try:
        config = _load_and_validate(args.config)
        converter = get_converter(args.client)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except UnknownClientError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except _ExitError as exc:
        return exc.code

    result = converter.convert(config)
    for warning in result.warnings:
        print(f"warning: {warning}", file=sys.stderr)

    text = _dumps(result.config)
    if args.out:
        _write_file(args.out, text)
        print(f"wrote {args.out}")
    else:
        print(text)
    return 0


def _cmd_sync(args) -> int:
    try:
        config = _load_and_validate(args.config)
        client_ids = args.clients or available_clients()
        converters = [get_converter(cid) for cid in client_ids]
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except UnknownClientError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except _ExitError as exc:
        return exc.code

    for converter in converters:
        result = converter.convert(config)
        target_dir = os.path.join(args.out_dir, converter.client_id)
        os.makedirs(target_dir, exist_ok=True)
        target = os.path.join(target_dir, converter.output_filename)
        _write_file(target, _dumps(result.config))
        print(f"wrote {target}")
        for warning in result.warnings:
            print(f"  warning: {warning}", file=sys.stderr)
    return 0


def _cmd_import(args) -> int:
    try:
        converter = get_converter(args.client)
        client_config = load_canonical(args.infile)
    except UnknownClientError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if not converter.supports_import:
        print(
            f"error: {converter.display_name} configs cannot be imported",
            file=sys.stderr,
        )
        return 1

    result = converter.to_canonical(client_config)
    _print_warnings(result.warnings)

    # Validation here is advisory: surface anything the source could not express
    # cleanly, but still emit the canonical so the user can finish it by hand.
    for issue in validate_canonical(result.canonical):
        print(f"warning: imported config needs attention at {issue}", file=sys.stderr)

    text = _dumps(result.canonical)
    if args.out:
        _write_file(args.out, text)
        print(f"wrote {args.out}")
        print(
            f"note: this file may hold tokens; run 'chmod 600 {args.out}'",
            file=sys.stderr,
        )
    else:
        print(text)
    return 0


def _cmd_transfer(args) -> int:
    try:
        client_config = load_canonical(args.infile)
        result = transfer(args.source, args.target, client_config)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except UnknownClientError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except TransferError as exc:
        print(f"error: {args.infile} did not produce a valid canonical config:", file=sys.stderr)
        for issue in exc.issues:
            print(f"  {issue}", file=sys.stderr)
        return 1

    _print_warnings(result.warnings)
    text = _dumps(result.config)
    if args.out:
        _write_file(args.out, text)
        print(f"wrote {args.out}")
    else:
        print(text)
    return 0


def _cmd_merge(args) -> int:
    configs = []
    try:
        for source in args.sources:
            configs.append(_load_and_validate(source))
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except _ExitError as exc:
        return exc.code

    try:
        result = merge(configs, on_conflict=args.on_conflict)
    except MergeConflictError as exc:
        print(f"error: {exc}", file=sys.stderr)
        print(
            "re-run with --on-conflict first or last to choose which one wins",
            file=sys.stderr,
        )
        return 1

    _print_warnings(result.warnings)
    text = _dumps(result.canonical)
    if args.out:
        _write_file(args.out, text)
        print(f"wrote {args.out}")
        print(
            f"note: this file may hold tokens; run 'chmod 600 {args.out}'",
            file=sys.stderr,
        )
    else:
        print(text)
    return 0


def _cmd_list_clients(args) -> int:
    for client_id in available_clients():
        converter = get_converter(client_id)
        print(f"{client_id:16} {converter.display_name}")
        hint = converter.default_path_hint()
        if hint:
            print(f"{'':16} {hint}")
    return 0


def _print_warnings(warnings) -> None:
    for warning in warnings:
        print(f"warning: {warning}", file=sys.stderr)


def _dumps(config: dict) -> str:
    return json.dumps(config, indent=2, ensure_ascii=False) + "\n"


def _write_file(path: str, text: str) -> None:
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)

    # Generated configs can contain the same environment values and
    # authorization headers as the canonical file. Create them owner-only, and
    # tighten an existing file before writing new contents into it.
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
    descriptor = os.open(path, flags, 0o600)
    try:
        if os.name == "posix":
            os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            descriptor = -1
            handle.write(text)
    finally:
        if descriptor >= 0:
            os.close(descriptor)


if __name__ == "__main__":
    sys.exit(main())
