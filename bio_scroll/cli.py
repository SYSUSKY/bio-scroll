#!/usr/bin/env python3
"""Local project commands. Existing record and export commands remain available."""
from __future__ import annotations

import argparse
import difflib
import json
import sys
import zipfile
from pathlib import Path

from bio_scroll.core.errors import error_payload, format_error_json
from bio_scroll.exporters import docx as docx_exporter
from bio_scroll.exporters import metadata as metadata_exporter
from bio_scroll.records import create as create_record
from bio_scroll.records import doctor as project_doctor
from bio_scroll.records import handoff as handoff_report
from bio_scroll.records import ledger_reconcile, transactions
from bio_scroll.records import manifest as manifest_tool
from bio_scroll.records import quickstart as quickstart_project
from bio_scroll.records import validate as validate_record
from bio_scroll.records.doctor_output import format_report, quote_path
from bio_scroll.records.history import snapshot, verification_failures, verify_history
from bio_scroll.records.history_chain import project_chain, record_chain
from bio_scroll.records.lifecycle import (
    amend,
    finalize,
    history_entries,
    restore_record,
)
from bio_scroll.records.project import backup, init_project, rebuild, restore
from bio_scroll.records.project_index import build_index, search_project
from bio_scroll.records.project_snapshot import load_snapshot


def _call(entry, argv: list[str]) -> int:
    """Run an in-process command while preserving its exit status."""
    try:
        result = entry(argv)
        return 0 if result is None else int(result)
    except SystemExit as exc:
        code = exc.code
        if code is not None and not isinstance(code, int):
            if "--json" in argv:
                print(format_error_json(error_payload(ValueError(str(code)), module="cli")))
            else:
                print(code, file=sys.stderr)
            return 1
        return 0 if code is None else code


def run(argv: list[str]) -> int:
    commands = {
        "new": create_record.main,
        "export": metadata_exporter.main,
        "word": docx_exporter.main,
        "manifest": manifest_tool.main,
    }
    if argv and argv[0] in commands:
        return _call(commands[argv[0]], argv[1:])
    parser = argparse.ArgumentParser(description="BioScroll projects. Also use new, export, word or manifest --help.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for cmd in ("init", "list", "search", "validate", "rebuild", "backup"):
        p = sub.add_parser(cmd)
        p.add_argument("directory", type=Path)
        if cmd == "search":
            p.add_argument("query")
            p.add_argument("--context", type=int, default=1, help="Matching-line context on each side")
            p.add_argument("--limit", type=int, default=20, help="Maximum matching records")
            p.add_argument("--case-sensitive", action="store_true", help="Match case literally")
        if cmd in ("list", "search", "validate"):
            p.add_argument("--json", action="store_true")
        if cmd == "validate":
            p.add_argument("--strict", action="store_true", help="Explicitly request the default strict checks")
        if cmd in ("backup", "rebuild"):
            p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("doctor")
    p.add_argument("directory", type=Path)
    p.add_argument("--json", action="store_true")
    p.add_argument("--deep", action="store_true", help="Verify every manifest file hash")
    p.add_argument("--strict", action="store_true", help="Treat warnings as failures")
    p = sub.add_parser("quickstart")
    p.add_argument(
        "directory",
        nargs="?",
        type=Path,
        default=Path("../bioscroll-demo"),
        help="New demo directory outside the BioScroll installation",
    )
    p = sub.add_parser("snapshot")
    p.add_argument("record", type=Path)
    p.add_argument("--author", required=True)
    p.add_argument("--reason", required=True)
    for cmd in ("finalize", "amend"):
        p = sub.add_parser(cmd)
        p.add_argument("record", type=Path)
        p.add_argument("--author", required=True)
        p.add_argument("--reason", required=True)
        if cmd == "amend":
            p.add_argument("--accept-drift", action="store_true",
                           help="Accept edits made outside the lifecycle after reviewing the diff")
    p = sub.add_parser("history")
    p.add_argument("record", type=Path)
    p.add_argument("--json", action="store_true")
    p.add_argument("--verify", action="store_true", help="Verify snapshot hashes")
    p.add_argument("--index", action="store_true", help="Show the record revision chain")
    p.add_argument("--project", action="store_true", help="Analyze the project-level revision chain")
    p = sub.add_parser("restore-record")
    p.add_argument("record", type=Path)
    p.add_argument("--version", required=True)
    p.add_argument("--out", type=Path, help="New copy path (default: .bioscroll/restored/)")
    p.add_argument("--verify", action="store_true", help="Verify snapshot hashes before restoring")
    p = sub.add_parser("diff")
    p.add_argument("before", type=Path)
    p.add_argument("after", type=Path)
    p = sub.add_parser("restore")
    p.add_argument("archive", type=Path)
    p.add_argument("destination", type=Path)
    p.add_argument(
        "--allow-legacy",
        action="store_true",
        help="Accept an older archive without backup-manifest.json after reviewing its contents",
    )
    p = sub.add_parser("transaction")
    p.add_argument("action", choices=["status", "inspect", "rollback", "complete"])
    p.add_argument("target", type=Path)
    p.add_argument("--transaction-id", default="")
    p.add_argument("--json", action="store_true")
    transaction_mode = p.add_mutually_exclusive_group()
    transaction_mode.add_argument("--dry-run", action="store_true")
    transaction_mode.add_argument("--apply", action="store_true")
    p = sub.add_parser("ledger")
    p.add_argument("action", choices=["check", "reconcile"])
    p.add_argument("directory", type=Path)
    p.add_argument("--json", action="store_true")
    p.add_argument("--strict", action="store_true", help="Treat unknown ledger rows as failures")
    ledger_mode = p.add_mutually_exclusive_group()
    ledger_mode.add_argument("--dry-run", action="store_true")
    ledger_mode.add_argument("--apply", action="store_true")
    p.add_argument("--sync-record-fields", action="store_true")
    p = sub.add_parser("handoff")
    p.add_argument("--backup", type=Path, help="Verify an external ZIP against this project")
    p.add_argument("directory", type=Path)
    p.add_argument("--json", action="store_true")
    p.add_argument("--strict", action="store_true")
    p.add_argument(
        "--summary",
        action="store_true",
        help="Print only the short handoff brief (ignored with --json)",
    )
    args = parser.parse_args(argv)
    if args.cmd == "init":
        project = init_project(args.directory)
        print(f"Initialized: {project['root']}")
        print(f"Ledger:      {project['ledger']} ({'created' if project['ledger_created'] else 'kept'})")
        print("Next:")
        experiments = Path(project["root"]) / "experiments"
        print(
            "  python -m bio_scroll new --type \"<type>\" --title \"<title>\" "
            f"--outdir {quote_path(str(experiments))}"
        )
        print(f"  python -m bio_scroll doctor {quote_path(project['root'])} --deep")
    elif args.cmd == "quickstart":
        project = quickstart_project.create(args.directory)
        print(f"Created: {project['target']}")
        print(f"Record:  {project['record']}")
        print(f"Manifest: {project['manifest']}")
        print(f"Word:    {project['word']}")
        print(f"Ledger:  {project['ledger']}")
        summary = project["doctor"]["summary"]
        print(
            f"Doctor:  passed (records: {summary['records']}, "
            f"warnings: {summary['warnings']})"
        )
        print("Next:")
        target = Path(project["target"])
        experiments = target / "experiments"
        print(f"  python -m bio_scroll doctor {quote_path(str(target))} --deep")
        print(f"  python -m bio_scroll validate {quote_path(str(experiments))} --json")
    elif args.cmd == "transaction":
        if args.action == "status":
            if not args.target.is_dir():
                raise ValueError("PROJECT_NOT_FOUND: transaction status needs an existing project directory")
            report = transactions.list_transactions(args.target)
            if args.json:
                print(json.dumps(report, ensure_ascii=False, indent=2))
            else:
                print(f"Transactions: {len(report['transactions'])}")
                for item in report["transactions"]:
                    print(f"  {item['transaction_id']} [{item['state']}] {item.get('operation', '')}")
            return 1 if any(
                issue.get("severity") == "error"
                for item in report["transactions"]
                for issue in item.get("issues", [])
            ) else 0
        else:
            if not args.target.exists():
                raise ValueError("PROJECT_NOT_FOUND: transaction actions need an existing record file")
            if not args.target.is_file():
                raise ValueError("RECORD_REQUIRED: transaction actions need a record file, not a project directory")
            if not args.transaction_id:
                raise ValueError("TRANSACTION_NOT_FOUND: provide --transaction-id")
            if args.action == "inspect":
                report = transactions.inspect_transaction(args.target, args.transaction_id)
            elif args.action == "rollback":
                report = transactions.rollback_transaction(args.target, args.transaction_id, apply=args.apply)
            else:
                report = transactions.complete_transaction(args.target, args.transaction_id, apply=args.apply)
            if args.json:
                print(json.dumps(report, ensure_ascii=False, indent=2))
            else:
                print(f"Transaction: {report['transaction_id']} ({report['state']})")
                for issue in report["issues"]:
                    print(f"  [{issue['severity'].capitalize()}] {issue['code']}: {issue['message']}")
                if not args.apply:
                    print("Dry run: no files were written")
            return 1 if any(item.get("severity") == "error" for item in report["issues"]) else 0
    elif args.cmd == "ledger":
        if not args.directory.is_dir():
            raise ValueError("PROJECT_NOT_FOUND: ledger target must be an existing project directory")
        plan = ledger_reconcile.plan_reconcile(args.directory, sync_record_fields=args.sync_record_fields)
        if args.action == "reconcile" and args.apply:
            backup_path = ledger_reconcile.apply_reconcile(args.directory, plan)
            plan["backup"] = str(backup_path) if backup_path else None
        if args.json:
            print(json.dumps(plan, ensure_ascii=False, indent=2))
        else:
            print(f"Ledger: {plan['ledger']}")
            print(f"Safe changes: {len(plan['changes'])}; conflicts: {len(plan['conflicts'])}")
            for conflict in plan["conflicts"]:
                print(f"  [Error] {conflict['code']}: {conflict['message']}")
            if args.action == "reconcile" and not args.apply:
                print("Dry run: no ledger changes were written")
        check = plan
        if args.strict and args.action == "reconcile" and args.apply:
            check = ledger_reconcile.plan_reconcile(args.directory)
        return 1 if check["conflicts"] or (args.strict and (check["unknown_rows"] or check["changes"])) else 0
    elif args.cmd == "handoff":
        report = handoff_report.build_report(args.directory, strict=args.strict, backup_path=args.backup)
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        elif args.summary:
            print(handoff_report.brief_text(report))
        else:
            summary = report["summary"]
            print(f"Handoff: {'passed' if report['passed'] else 'needs review'}")
            print(f"Records: {summary['records']}; finalized: {summary['finalized']}; drafts: {summary['drafts']}")
            if args.backup is not None:
                print(f"Backup: {report['sections']['backup']['status']}")
            print(f"Issues: {summary['errors']} errors, {summary['warnings']} warnings, {summary['infos']} info")
            for issue in report["issues"]:
                severity = str(issue.get("severity", "warning")).capitalize()
                print(f"  [{severity}] {issue.get('code', 'ISSUE')}: {issue.get('message', '')}")
            for action in report["actions"]:
                print(f"next: {action}")
        return 0 if report["passed"] else 1
    elif args.cmd == "snapshot":
        print(snapshot(args.record, args.author, args.reason))
    elif args.cmd == "finalize":
        marker = finalize(args.record, args.author, args.reason)
        print(f"Finalized: {args.record}")
        print(f"Marker: {marker}")
    elif args.cmd == "amend":
        print(f"Opened for amendment: {amend(args.record, args.author, args.reason, args.accept_drift)}")
    elif args.cmd == "history" and args.project:
        chain = project_chain(args.record)
        if args.json:
            print(json.dumps(chain, ensure_ascii=False, indent=2))
        else:
            print(f"Records: {chain['summary']['records']}; snapshots: {chain['summary']['snapshots']}; issues: {chain['summary']['issues']}")
            for issue in chain["issues"]:
                print(f"  [{issue['severity'].capitalize()}] {issue['code']}: {issue['message']}")
        return 1 if any(issue.get("severity") == "error" for issue in chain["issues"]) else 0
    elif args.cmd == "history" and args.index:
        chain = record_chain(args.record)
        if args.json:
            print(json.dumps(chain, ensure_ascii=False, indent=2))
        else:
            print(f"Record: {chain.get('record_id', '-')}; snapshots: {len(chain.get('snapshots', []))}; issues: {len(chain.get('issues', []))}")
            for issue in chain.get("issues", []):
                print(f"  [{issue['severity'].capitalize()}] {issue['code']}: {issue['message']}")
        return 1 if any(issue.get("severity") == "error" for issue in chain.get("issues", [])) else 0
    elif args.cmd == "history":
        entries = history_entries(args.record)
        issues = verify_history(args.record) if args.verify else []
        failures = verification_failures(issues) if args.verify else []
        if args.json:
            if args.verify:
                payload = {
                    "schema_version": "1.0",
                    "passed": not failures,
                    "revisions": entries,
                    "issues": [issue.to_dict() for issue in issues],
                }
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                print(json.dumps(entries, ensure_ascii=False, indent=2))
        elif not entries:
            print("No revisions")
        else:
            for entry in entries:
                print(f"{entry['version']}\t{entry['status']}\t{entry['author']}\t{entry['reason']}")
        if args.verify:
            if not args.json:
                for issue in issues:
                    location = f" ({issue.location})" if issue.location else ""
                    print(f"  [{issue.severity.capitalize()}] {issue.code}: {issue.message}{location}")
                print(f"History verification: {'passed' if not failures else 'failed'}")
            return 1 if failures else 0
    elif args.cmd == "restore-record":
        print(f"Restored: {restore_record(args.record, args.version, args.out, verify=args.verify)}")
    elif args.cmd == "doctor":
        report = project_doctor.scan(args.directory, deep=args.deep, strict=args.strict)
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(format_report(report))
        return 0 if report["passed"] else 1
    elif args.cmd == "diff":
        a, b = args.before, args.after
        print("\n".join(difflib.unified_diff(a.read_text(encoding="utf-8").splitlines(),
              b.read_text(encoding="utf-8").splitlines(), str(a), str(b), lineterm="")))
    elif args.cmd == "backup":
        backup(args.directory, args.out)
    elif args.cmd == "restore":
        restore(args.archive, args.destination, allow_legacy=args.allow_legacy)
    elif args.cmd == "list":
        index = build_index(args.directory)
        if args.json:
            print(json.dumps(index, ensure_ascii=False, indent=2))
        else:
            for record in index["records"]:
                display = Path(args.directory) / record["path"]
                print(f"{record['record_id'] or '-'}\t{record['status'] or '-'}\t{display}")
    elif args.cmd == "search":
        result = search_project(
            args.directory,
            args.query,
            context_lines=args.context,
            limit=args.limit,
            case_sensitive=args.case_sensitive,
        )
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            for match in result["matches"]:
                display = Path(args.directory) / match["path"]
                print(f"{match['record_id'] or '-'}\t{match['status'] or '-'}\t{display}")
    else:
        if args.cmd == "validate" and args.directory.is_file():
            flags = ["--strict"] + (["--json"] if args.json else [])
            return _call(validate_record.main, [*flags, str(args.directory)])
        if not args.directory.is_dir():
            raise ValueError(f"PROJECT_NOT_FOUND: {args.directory}")
        project_snapshot = load_snapshot(args.directory)
        discovery = project_snapshot.discovery_dict()
        records = discovery["records"]
        if discovery["errors"]:
            if args.cmd == "rebuild" or not args.json:
                for error in discovery["errors"]:
                    print(f"RECORD_SCAN_ERROR: {error['location']}: {error['message']}", file=sys.stderr)
                return 1
            print(json.dumps({
                "schema_version": "1.0",
                "passed": False,
                "summary": {"records": len(records), "errors": len(discovery["errors"]), "warnings": 0, "suggestions": 0},
                "records": [],
                "error": "RECORD_SCAN_ERROR",
                "details": [item["message"] for item in discovery["errors"]],
            }, ensure_ascii=False, indent=2))
            return 1
        if args.cmd == "validate":
            if not records:
                print('{"schema_version":"1.0","passed":false,"summary":{"records":0,"errors":0,"warnings":0,"suggestions":0},"records":[],"error":"NO_RECORDS"}' if args.json else "No records")
                return 1
            flags = ["--strict"] + (["--json"] if args.json else [])
            record_paths = [record.path for record in records]
            return _call(validate_record.main, [*flags, *map(str, record_paths)])
        rebuild(args.directory, records, args.out)
    return 0


def main(argv: list[str] | None = None) -> int:
    """Run the project CLI and normalize user-facing errors."""
    args = sys.argv[1:] if argv is None else argv
    try:
        return run(args)
    except BrokenPipeError:
        # Downstream of a closed pipe (for example `head`) should not print a traceback.
        return 0
    except SystemExit as exc:
        code = exc.code
        if code is None:
            return 0
        if isinstance(code, int):
            return code
        if "--json" in args:
            print(format_error_json(error_payload(ValueError(str(code)), module="cli")))
        else:
            print(str(code), file=sys.stderr)
        return 1
    except (OSError, ValueError, zipfile.BadZipFile, json.JSONDecodeError, RuntimeError) as exc:
        payload = error_payload(exc, module="cli")
        if "--json" in args:
            print(format_error_json(payload))
        else:
            print(f"{payload['error']}: {payload['message']}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
