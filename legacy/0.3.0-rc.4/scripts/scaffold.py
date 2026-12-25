#!/usr/bin/env python3
"""Render the bundled DSH tool template using caller-verified versions.

Python 3.10+, standard library only. No installation, network request, or
package-manager invocation is performed. Version syntax checks are intentionally
conservative; they do not prove registry availability or peer compatibility.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


VERSION_TOKENS = {
    "dsh": "__DSH_RANGE__",
    "node": "__NODE_RANGE__",
    "@deepseek-ai/cordis": "__CORDIS_VERSION__",
    "@deepseek-ai/dsh-tools": "__TOOLS_VERSION__",
    "@deepseek-ai/schemastery": "__SCHEMASTERY_VERSION__",
    "typescript": "__TYPESCRIPT_VERSION__",
}
PACKAGE_PART = re.compile(r"[a-z0-9][a-z0-9._-]*\Z", re.ASCII)
VERSION_CHARS = re.compile(r"[A-Za-z0-9.\-+^~*<>=| ]+\Z", re.ASCII)
UNKNOWN_TOKEN = re.compile(rb"__[A-Z][A-Z0-9_]*__")


def validate_name(name: str) -> str:
    """Accept conservative npm names and return their readable plugin id."""
    if not name or len(name) > 214:
        raise ValueError("package name must contain 1 to 214 characters")
    parts = name[1:].split("/") if name.startswith("@") else [name]
    if (name.startswith("@") and len(parts) != 2) or any(
        not PACKAGE_PART.fullmatch(part) for part in parts
    ):
        raise ValueError("invalid npm package name; use lowercase name or @scope/name")
    if not name.startswith("@") and name in {"node_modules", "favicon.ico"}:
        raise ValueError("reserved npm package name")
    return "-".join(parts)


def load_versions(path: Path) -> dict[str, str]:
    """Read explicit values without filling in or inventing any versions."""
    try:
        versions = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise ValueError(f"cannot read versions file: {error}") from error
    if not isinstance(versions, dict):
        raise ValueError("versions file must contain a JSON object")
    result = {}
    for key in VERSION_TOKENS:
        value = versions.get(key)
        if not isinstance(value, str) or not value or not value.strip():
            raise ValueError(f"versions[{key!r}] must be a nonempty string")
        if not VERSION_CHARS.fullmatch(value) or not any(char.isdigit() for char in value):
            raise ValueError(f"invalid version/range for {key}: use explicit semver-safe text")
        if "*" in value or re.search(r"(?:^|[. <>=~^|])[xX](?=$|[. |])", value):
            raise ValueError(f"invalid version/range for {key}: wildcards are not accepted")
        if "latest" in value.lower():
            raise ValueError(f"invalid version/range for {key}: latest is not accepted")
        result[key] = value
    return result


def render_template(template: Path, replacements: dict[str, str]) -> dict[Path, bytes]:
    """Validate and render every asset in memory before touching the output."""
    if not template.is_dir() or template.is_symlink():
        raise ValueError(f"template directory is missing or a symlink: {template}")
    rendered = {}
    for source in sorted(template.rglob("*")):
        if source.is_symlink():
            raise ValueError(f"template symlinks are not supported: {source}")
        if not source.is_file():
            continue
        content = source.read_bytes()
        for token, value in replacements.items():
            content = content.replace(token.encode("ascii"), value.encode("utf-8"))
        unresolved = UNKNOWN_TOKEN.search(content)
        if unresolved:
            raise ValueError(f"unresolved template token {unresolved.group().decode()} in {source.name}")
        rendered[source.relative_to(template)] = content
    if Path("package.json") not in rendered or Path("src/index.ts") not in rendered:
        raise ValueError("template must contain package.json and src/index.ts")
    try:
        package = json.loads(rendered[Path("package.json")].decode("utf-8-sig"))
    except (UnicodeError, ValueError) as error:
        raise ValueError(f"rendered package.json is invalid JSON: {error}") from error
    if not isinstance(package, dict):
        raise ValueError("rendered package.json must be an object")
    return rendered


def publish_tree(staged: Path, output: Path) -> None:
    """Publish without replacing an existing target.

    Windows rename is atomic and refuses an existing directory. Portable POSIX
    rename can replace an empty directory, so reserve the destination exclusively
    there and move the staged children; that fallback is not all-or-nothing.
    """
    if os.name == "nt":
        os.rename(staged, output)
        return
    output.mkdir()  # exclusive reservation; never overwrite even an empty dir
    for child in staged.iterdir():
        shutil.move(str(child), str(output / child.name))


def scaffold_target(version: str, name: str, output: Path) -> int:
    """Use the selected release's own generator, including its validation rules."""
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+-rc\.[0-9]+", version):
        raise ValueError("--target requires an exact DSH RC version")
    root = Path(__file__).resolve().parents[1]
    current = json.loads((root / "assets/baseline.json").read_text(encoding="utf-8"))
    if version != current["version"]:
        legacy = root / "legacy"
        index = json.loads((legacy / "index.json").read_text(encoding="utf-8"))
        if version not in index["versions"]:
            raise ValueError(f"unsupported DSH target: {version}")
        root = legacy / version
        baseline = json.loads((root / "assets/baseline.json").read_text(encoding="utf-8"))
        if baseline["version"] != version or baseline["commit"] != index["versions"][version]["commit"]:
            raise ValueError(f"snapshot does not match index: {version}")
    versions = root / "assets/versions.example.json"
    if load_versions(versions)["@deepseek-ai/dsh-tools"] != version:
        raise ValueError(f"unexpected dsh-tools version for {version}")
    return subprocess.run([
        sys.executable, str(root / "scripts/scaffold.py"), "--name", name,
        "--output", str(output), "--versions", str(versions),
    ]).returncode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True, help="npm package name, e.g. @acme/dsh-hello")
    parser.add_argument("--output", required=True, type=Path, help="new output directory; must not exist")
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--versions", type=Path, help="JSON object of caller-verified versions")
    selection.add_argument("--target", help="exact current or archived DSH version")
    args = parser.parse_args(argv)
    try:
        if args.target is not None:
            return scaffold_target(args.target, args.name, args.output)
        plugin_id = validate_name(args.name)
        versions = load_versions(args.versions)
        output = args.output.expanduser().absolute()
        if os.path.lexists(output):
            raise ValueError(f"output already exists; refusing to overwrite: {output}")
        if any(parent.exists() and not parent.is_dir() for parent in output.parents):
            raise ValueError("output parent exists and is not a directory")
        replacements = {token: versions[key] for key, token in VERSION_TOKENS.items()}
        replacements.update({
            "__PACKAGE_NAME__": args.name,
            "__PLUGIN_ID__": plugin_id,
            # This token occupies a complete YAML JSON-string value, including quotes.
            "__ENTRY_ABSOLUTE_JSON__": json.dumps((output / "src" / "index.ts").as_posix(), ensure_ascii=False),
        })
        template = Path(__file__).resolve().parents[1] / "assets" / "tool-plugin"
        rendered = render_template(template, replacements)
        # Every argument and asset is validated before the first output write.
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".dsh-scaffold-", dir=output.parent) as temporary:
            staged = Path(temporary)
            for relative, content in rendered.items():
                target = staged / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
            if os.path.lexists(output):
                raise ValueError(f"output already exists; refusing to overwrite: {output}")
            publish_tree(staged, output)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(f"Created {output}")
    print("Versions were supplied by the caller; registry availability and compatibility were not checked.")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
