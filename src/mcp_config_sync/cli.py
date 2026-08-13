"""Command line entry point.

Subcommands:

* ``validate``     check the canonical config and report every problem.
* ``convert``      print or write one client's config.
* ``sync``         write every client's config into an output directory.
* ``check``        report missing or stale generated files without writing.
* ``import``       read a client's own file back into the canonical shape.
* ``transfer``     move a setup straight from one client's file to another.
* ``merge``        combine several canonical configs into one.
* ``list-clients`` show the registered clients.

The canonical file defaults to ``config.json`` in the current directory, which
is the gitignored, ``chmod 600`` file that holds your tokens.
"""

from __future__ import annotations

import argparse
import errno
import json
import os
import shlex
import subprocess
import sys
import tempfile

from .canonical import ConfigError, load_canonical, permission_warnings
from .operations import MergeConflictError, TransferError, merge, transfer
from .registry import UnknownClientError, available_clients, get_converter
from .validate import validate_canonical

DEFAULT_CONFIG = "config.json"


class _ActionableArgumentParser(argparse.ArgumentParser):
    """Add a recovery command to every command-line syntax error."""

    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        print(
            f"{self.prog}: error: {message}. "
            f"Run '{self.prog} --help', correct the arguments, then retry",
            file=sys.stderr,
        )
        raise SystemExit(2)


def main(argv=None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "handler", None):
        print("error: choose a command shown below, then retry", file=sys.stderr)
        parser.print_help()
        return 1
    return args.handler(args)


def _build_parser() -> argparse.ArgumentParser:
    parser = _ActionableArgumentParser(
        prog="mcp-config-sync",
        description="Keep one canonical MCP config and generate client files from it.",
    )
    subparsers = parser.add_subparsers(
        dest="command", parser_class=_ActionableArgumentParser
    )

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
        "--out-dir",
        default="generated",
        help="output directory (default: generated)",
    )
    sync_parser.add_argument(
        "--client",
        action="append",
        dest="clients",
        help="limit to this client id; may be repeated",
    )
    sync_parser.set_defaults(handler=_cmd_sync)

    check_parser = subparsers.add_parser(
        "check", help="report missing or stale generated client files without writing"
    )
    _add_config_arg(check_parser)
    check_parser.add_argument(
        "--out-dir",
        default="generated",
        help="output directory to check (default: generated)",
    )
    check_parser.add_argument(
        "--client",
        action="append",
        dest="clients",
        help="limit to this client id; may be repeated",
    )
    check_parser.set_defaults(handler=_cmd_check)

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
        print(
            f"{path} is not valid. Fix the entries listed below, "
            "then rerun the same command:",
            file=sys.stderr,
        )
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
        if not _write_or_report(args.out, text):
            return 1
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

    planned = []
    for converter in converters:
        result = converter.convert(config)
        target_dir = os.path.join(args.out_dir, converter.client_id)
        target = os.path.join(target_dir, converter.output_filename)
        planned.append((target, _dumps(result.config), result.warnings))

    written = 0
    for target, text, warnings in planned:
        if not _write_or_report(target, text):
            if written:
                print(
                    f"note: {written} file(s) were written before sync stopped. "
                    "Fix the reported path and rerun the same sync command; "
                    "repeated writes are safe",
                    file=sys.stderr,
                )
            return 1
        print(f"wrote {target}")
        written += 1
        for warning in warnings:
            print(f"  warning: {warning}", file=sys.stderr)
    return 0


def _cmd_check(args) -> int:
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

    sync_parts = ["mcp-config-sync", "sync", "--out-dir", args.out_dir]
    if args.config != DEFAULT_CONFIG:
        sync_parts.extend(("--config", args.config))
    for client_id in args.clients or []:
        sync_parts.extend(("--client", client_id))
    if os.name == "nt":
        sync_command = subprocess.list2cmdline(sync_parts)
    else:
        sync_command = shlex.join(sync_parts)

    needs_sync = False
    for converter in converters:
        result = converter.convert(config)
        target = os.path.join(
            args.out_dir, converter.client_id, converter.output_filename
        )
        expected = _dumps(result.config)
        for warning in result.warnings:
            print(f"  warning: {warning}", file=sys.stderr)
        try:
            with open(target, "r", encoding="utf-8") as handle:
                actual = handle.read()
                mode = os.fstat(handle.fileno()).st_mode
        except FileNotFoundError:
            print(f"missing {target}; run '{sync_command}'")
            needs_sync = True
            continue
        except IsADirectoryError:
            print(
                f"error: expected a generated file but found a directory at {target}. "
                f"Move that directory, then run '{sync_command}'",
                file=sys.stderr,
            )
            needs_sync = True
            continue
        except PermissionError:
            print(
                f"error: cannot read {target}: permission denied. "
                "Grant read access or choose another output directory, then retry",
                file=sys.stderr,
            )
            needs_sync = True
            continue
        except UnicodeDecodeError:
            print(
                f"error: {target} is not UTF-8 text. Run '{sync_command}' "
                "to replace it with generated JSON",
                file=sys.stderr,
            )
            needs_sync = True
            continue
        except OSError as exc:
            reason = exc.strerror or str(exc)
            print(
                f"error: cannot read {target}: {reason}. "
                "Check the path and file access, then retry",
                file=sys.stderr,
            )
            needs_sync = True
            continue

        if actual != expected:
            print(f"stale {target}; run '{sync_command}'")
            needs_sync = True
        elif os.name == "posix" and mode & 0o077:
            print(f"unsafe permissions on {target}; run 'chmod 600 {target}'")
            needs_sync = True
        else:
            print(f"current {target}")

    return 1 if needs_sync else 0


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
            f"error: {converter.display_name} configs cannot be imported. "
            "Choose a client with import support, then retry",
            file=sys.stderr,
        )
        return 1

    try:
        result = converter.to_canonical(client_config)
    except (AttributeError, TypeError):
        print(
            f"error: {args.infile} does not have the documented object shape. "
            "Replace its server map with a JSON object, then retry",
            file=sys.stderr,
        )
        return 1
    _print_warnings(result.warnings)

    issues = validate_canonical(result.canonical)
    if issues:
        print(
            f"error: {args.infile} did not produce a valid canonical "
            "config:",
            file=sys.stderr,
        )
        for issue in issues:
            print(f"  {issue}", file=sys.stderr)
        print("fix the source entries listed above, then retry", file=sys.stderr)
        return 1

    text = _dumps(result.canonical)
    if args.out:
        if not _write_or_report(args.out, text):
            return 1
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
        print(
            f"error: {args.infile} did not produce a valid canonical config:",
            file=sys.stderr,
        )
        for issue in exc.issues:
            print(f"  {issue}", file=sys.stderr)
        print("fix the source entries listed above, then retry", file=sys.stderr)
        return 1

    _print_warnings(result.warnings)
    text = _dumps(result.config)
    if args.out:
        if not _write_or_report(args.out, text):
            return 1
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
        if not _write_or_report(args.out, text):
            return 1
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

    # Stage beside the destination, then replace it in one filesystem operation.
    # A failed write cannot truncate the last good config. mkstemp uses mode 600.
    target_dir = parent or "."
    prefix = f".{os.path.basename(path)}."
    descriptor = -1
    staged_path = None
    try:
        descriptor, staged_path = tempfile.mkstemp(
            dir=target_dir, prefix=prefix, suffix=".tmp", text=True
        )
        if os.name == "posix":
            os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            descriptor = -1
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(staged_path, path)
        staged_path = None
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        if staged_path is not None:
            try:
                os.unlink(staged_path)
            except OSError:
                pass


def _write_or_report(path: str, text: str) -> bool:
    try:
        _write_file(path, text)
        return True
    except OSError as exc:
        reason = exc.strerror or str(exc)
        if isinstance(exc, PermissionError):
            action = "Grant write access to the parent directory or choose another path"
        elif isinstance(exc, IsADirectoryError):
            action = "Choose a file path instead of a directory"
        elif isinstance(exc, (FileExistsError, NotADirectoryError)):
            action = "Move the conflicting path or choose another destination"
        elif exc.errno == errno.ENOSPC:
            action = "Free disk space or choose another output directory"
        else:
            action = "Check the path, directory access, and free disk space"
        print(
            f"error: cannot write {path}: {reason}. {action}, then retry",
            file=sys.stderr,
        )
        return False


if __name__ == "__main__":
    sys.exit(main())
