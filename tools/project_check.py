"""Read-only, bounded development policy checks. No third-party dependencies."""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys

MAX_FILES = 3_000
MAX_FILE = 1_048_576
MAX_TOTAL = 32 * 1_048_576
MAX_LIST_BYTES = 8 * 1_048_576
MAX_FINDINGS = 500

EXCLUDED_DIRS = frozenset({
    ".git", ".vs", "bin", "obj", "node_modules", "packages", "vendor",
    "third-party", "third_party", ".venv", "venv", "artifacts", "templates",
    ".codex", "__pycache__",
})
CODE_SUFFIXES = frozenset({
    ".cs", ".csproj", ".props", ".targets", ".sln", ".slnx", ".ps1", ".psm1",
    ".py", ".js", ".ts", ".tsx", ".sh", ".cmd", ".bat", ".cpp", ".h", ".c",
})
CODE_NAMES = frozenset({"global.json", "nuget.config", ".editorconfig", "directory.build.props"})
USES = re.compile(r"^\s*(?:-\s*)?uses:\s*(.*?)\s*$")
SHA = re.compile(r"[a-fA-F0-9]{40}$")
DOCKER_SHA = re.compile(r"docker://[^\s@]+@sha256:[a-fA-F0-9]{64}$")
DRAFT_FALSE = re.compile(r"^\s*(?:-\s*)?draft:\s*(?:false|['\"]false['\"])\s*(?:#.*)?$", re.I)
PUBLISH_EDIT = re.compile(r"\bgh\s+release\s+edit\b.*--draft(?:=|\s+)false\b", re.I)
PERSONAL_PATH = re.compile(r"(?:[a-z]:[\\/]{1,2}Users[\\/]{1,2}|/[Uu]sers/|/[h]ome/)[^\s'\"<>/\\]+", re.I)
CSJ_MARKER = re.compile(r"//CSJ,(?:class|enum|field|method|parameter|variable|property)=[^\s=,]+,[^,\r\n]+$")
PRIVATE_KEY_HEADER = re.compile(r"-{5}BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-{5}")
NULLABLE_DISABLED = re.compile(r"<Nullable>\s*disable\s*</Nullable>", re.I)

MESSAGES = {
    "DS001": "Root README is missing; confirm product usage documentation.",
    "DS002": "Root LICENSE/COPYING is missing; confirm the authorized license.",
    "DS003": "C# product has no root .editorconfig; check style configuration.",
    "DS004": "C# product has no root Directory.Build.props; review shared settings.",
    "DS005": "External action reference is unpinned or not statically verified.",
    "DS006": "Explicit non-draft or publication-like setting requires review.",
    "DS007": "Possible hard-coded personal PC path; inspect privately.",
    "DS008": "CSJ marker requires manual inspection.",
    "DS009": "Possible private-key header; review without exposing the value.",
    "DS010": "Nullable is explicitly disabled; confirm compatibility reason.",
    "DS011": "Static candidate could not be inspected within safe bounds.",
}


class UsageParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        # Do not echo arbitrary command-line values, including local paths.
        self.print_usage(sys.stderr)
        print("Invalid arguments. Use --help.", file=sys.stderr)
        raise SystemExit(64)


class CheckBlocked(Exception):
    """A prerequisite was not available; details are intentionally not echoed."""


@dataclass
class Report:
    candidates: int = 0
    scanned: int = 0
    skipped: int = 0
    findings: list[dict] = field(default_factory=list)
    truncated: bool = False

    def add(self, rule: str, severity: str, path: str, line: int = 0) -> None:
        # Leave one slot for the truncation notice.
        if len(self.findings) >= MAX_FINDINGS - 1:
            self.truncated = True
            return
        self.findings.append({
            "ruleId": rule, "severity": severity, "path": display_path(path),
            "line": line, "message": MESSAGES[rule],
        })

    def result(self, blocked: bool = False) -> dict:
        if self.truncated:
            self.findings.append({
                "ruleId": "DS011", "severity": "warning", "path": ".", "line": 0,
                "message": "Finding limit reached; remaining observations are unverified.",
            })
        errors = sum(item["severity"] == "error" for item in self.findings)
        warnings = sum(item["severity"] == "warning" for item in self.findings)
        if blocked:
            outcome, code = "BLOCKED", 3
        elif errors:
            outcome, code = "FAIL", 1
        elif self.scanned == 0:
            outcome, code = "UNVERIFIED", 4
        elif warnings or self.skipped or self.truncated:
            outcome, code = "PARTIAL", 2
        else:
            outcome, code = "PASS", 0
        return {
            "schemaVersion": 1, "checker": "DevelopmentSupport.StaticPolicy",
            "scope": "static-policy", "outcome": outcome, "exitCode": code,
            "counts": {
                "candidates": self.candidates, "scanned": self.scanned,
                "skipped": self.skipped, "errors": errors, "warnings": warnings,
            },
            "findings": self.findings,
        }


def display_path(name: str) -> str:
    if len(name) > 512 or any(ord(character) < 32 for character in name):
        return "<path unavailable>"
    return name


def git(root: Path, *arguments: str) -> bytes:
    # fsmonitor and untracked cache disabled; no shell, no product execution.
    try:
        result = subprocess.run(
            ["git", "--no-optional-locks", "-C", str(root), "-c", "core.fsmonitor=false",
             "-c", "core.untrackedCache=false", *arguments],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            check=False, timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise CheckBlocked from error
    if result.returncode != 0 or len(result.stdout) > MAX_LIST_BYTES:
        raise CheckBlocked
    return result.stdout


def relative_parts(name: str) -> tuple[str, ...]:
    path = PurePosixPath(name)
    if (
        not name or path.is_absolute() or "\\" in name or ":" in name
        or any(part in {"", ".", ".."} for part in name.split("/"))
        or any(ord(character) < 32 for character in name)
    ):
        raise CheckBlocked
    return path.parts


def reparse_or_symlink(info: object) -> bool:
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    )


def safe_regular_file(root: Path, name: str) -> tuple[Path, int]:
    current = root
    parts = relative_parts(name)
    for index, part in enumerate(parts):
        current = current / part
        info = current.lstat()
        if reparse_or_symlink(info):
            raise CheckBlocked
        if index == len(parts) - 1:
            if not stat.S_ISREG(info.st_mode):
                raise CheckBlocked
        elif not stat.S_ISDIR(info.st_mode):
            raise CheckBlocked
    if not current.resolve(strict=True).is_relative_to(root):
        raise CheckBlocked
    return current, info.st_size


def valid_metadata(root: Path, entries: set[str], predicate) -> bool:
    for name in entries:
        if "/" not in name and predicate(name.casefold()):
            try:
                _, length = safe_regular_file(root, name)
                if length > 0:
                    return True
            except (OSError, CheckBlocked):
                continue
    return False


def is_workflow(parts: tuple[str, ...]) -> bool:
    return (
        len(parts) >= 3 and parts[0].casefold() == ".github"
        and parts[1].casefold() == "workflows"
        and PurePosixPath(parts[-1]).suffix.casefold() in {".yml", ".yaml"}
    )


def is_candidate(parts: tuple[str, ...]) -> bool:
    directories = tuple(part.casefold() for part in parts[:-1])
    if any(part in EXCLUDED_DIRS for part in directories):
        return False
    if directories[:2] == ("docs", "evidence"):
        return False
    return (
        is_workflow(parts) or PurePosixPath(parts[-1]).suffix.casefold() in CODE_SUFFIXES
        or parts[-1].casefold() in CODE_NAMES
    )


def is_fixed_action(value: str) -> bool:
    value = value.split(" #", 1)[0].strip().strip("'\"")
    if value.startswith("./"):
        # Require a relative local path without traversal; review the action separately.
        try:
            relative_parts(value[2:])
        except CheckBlocked:
            return False
        return True
    if value.startswith("docker://"):
        return bool(DOCKER_SHA.fullmatch(value))
    if "@" not in value:
        return False
    reference, revision = value.rsplit("@", 1)
    components = reference.split("/")
    return (
        len(components) >= 2 and all(
            component not in {".", ".."} and re.fullmatch(r"[A-Za-z0-9_.-]+", component)
            for component in components
        ) and bool(SHA.fullmatch(revision))
    )


def inspect_text(report: Report, name: str, content: str, parts: tuple[str, ...]) -> None:
    suffix = PurePosixPath(name).suffix.casefold()
    workflow = is_workflow(parts)
    release_workflow = workflow and "release" in parts[-1].casefold()
    for number, line in enumerate(content.splitlines(), 1):
        stripped = line.strip()
        if workflow:
            uses = USES.match(line)
            if uses and not is_fixed_action(uses.group(1)):
                report.add("DS005", "error" if release_workflow else "warning", name, number)
            if not stripped.startswith("#") and (
                DRAFT_FALSE.match(line) or PUBLISH_EDIT.search(line)
            ):
                report.add("DS006", "error" if release_workflow else "warning", name, number)
        if PERSONAL_PATH.search(line):
            report.add("DS007", "warning", name, number)
        if suffix == ".cs" and stripped.startswith("//CSJ,"):
            if not CSJ_MARKER.fullmatch(stripped):
                report.add("DS008", "warning", name, number)
        if PRIVATE_KEY_HEADER.search(line):
            report.add("DS009", "error", name, number)
        if suffix in {".csproj", ".props"} and NULLABLE_DISABLED.search(line):
            report.add("DS010", "warning", name, number)


def run(root_arg: str) -> dict:
    report = Report()
    try:
        if root_arg.startswith(("\\\\", "//")):
            raise CheckBlocked  # do not access a UNC/network path
        root = Path(root_arg).resolve(strict=True)
        if not root.is_dir():
            raise CheckBlocked
        git_root = Path(git(root, "rev-parse", "--show-toplevel").decode("utf-8").strip()).resolve(strict=True)
        if root != git_root:
            raise CheckBlocked
        inventory = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
        entries = set(name.decode("utf-8") for name in inventory.split(b"\0") if name)
        # Reject malformed relative paths without echoing their contents.
        candidates = sorted((name, relative_parts(name)) for name in entries)
    except (OSError, RuntimeError, UnicodeError, CheckBlocked):
        report.add("DS011", "warning", ".")
        return report.result(blocked=True)

    if not valid_metadata(root, entries, lambda name: name == "readme" or name.startswith("readme.")):
        report.add("DS001", "warning", ".")
    if not valid_metadata(root, entries, lambda name: name in {"license", "copying"} or name.startswith(("license.", "copying."))):
        report.add("DS002", "warning", ".")

    candidates = [(name, parts) for name, parts in candidates if is_candidate(parts)]
    report.candidates = len(candidates)
    if any(PurePosixPath(name).suffix.casefold() == ".csproj" for name, _ in candidates):
        if not valid_metadata(root, entries, lambda name: name == ".editorconfig"):
            report.add("DS003", "warning", ".")
        if not valid_metadata(root, entries, lambda name: name == "directory.build.props"):
            report.add("DS004", "warning", ".")

    if len(candidates) > MAX_FILES:
        report.skipped += len(candidates) - MAX_FILES
        report.add("DS011", "warning", ".")
    consumed = 0
    for name, parts in candidates[:MAX_FILES]:
        try:
            path, length = safe_regular_file(root, name)
            remaining = min(MAX_FILE, MAX_TOTAL - consumed)
            if length > remaining or remaining <= 0:
                raise CheckBlocked
            with path.open("rb") as source:
                data = source.read(remaining + 1)
            if len(data) > remaining:
                raise CheckBlocked
            consumed += len(data)
            content = data.decode("utf-8-sig")
            if "\0" in content:
                raise CheckBlocked
        except (OSError, RuntimeError, UnicodeError, CheckBlocked):
            report.skipped += 1
            report.add("DS011", "warning", name)
            continue
        inspect_text(report, name, content, parts)
        report.scanned += 1
    return report.result()


def main() -> int:
    parser = UsageParser(description=__doc__)
    parser.add_argument("--root", required=True, help="Exact local Git root to inspect")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()
    try:
        result = run(args.root)
    except KeyboardInterrupt:
        return 130
    if args.format == "json":
        print(json.dumps(result, ensure_ascii=True, separators=(",", ":")))
    else:
        print(f"{result['outcome']} ({result['scope']})")
        print(json.dumps(result["counts"], ensure_ascii=True))
        for finding in result["findings"]:
            # ASCII escapes keep the console safe for non-ASCII paths and encodings.
            location = json.dumps(finding["path"], ensure_ascii=True)
            print(f"{finding['severity']} {finding['ruleId']} {location}:{finding['line']} {finding['message']}")
        print("Static policy only; not a build, security, license or release approval.")
    return result["exitCode"]


if __name__ == "__main__":
    raise SystemExit(main())
