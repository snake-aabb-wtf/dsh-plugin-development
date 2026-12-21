#!/usr/bin/env python3
"""Read-only static checks for a standard DSH bundle directory (Python 3.10+)."""
from __future__ import annotations

import argparse
import glob
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import sys
from typing import Any


LIMITATIONS = [
    "Does not execute plugin code or configuration expressions.",
    "Does not parse or validate YAML patch semantics.",
    "Does not typecheck, build, run tests, or launch DSH.",
    "Does not query registry versions or prove peer/engine compatibility.",
    "Does not prove the contents of an npm tarball; inspect npm pack output separately.",
]
BUNDLE_PLATFORMS = frozenset({
    "aix", "android", "darwin", "freebsd", "haiku", "linux",
    "openbsd", "sunos", "win32", "cygwin", "netbsd", "wsl",
})


def safe_local_path(root: Path, value: str) -> Path:
    """Reject traversal, absolute paths, alternate streams and symlink escapes."""
    if not value or not value.strip() or "\x00" in value:
        raise ValueError("path must be a nonempty string")
    normalized = value.replace("\\", "/")
    windows = PureWindowsPath(value)
    relative = PurePosixPath(normalized)
    if windows.drive or relative.is_absolute() or ":" in normalized or ".." in relative.parts:
        raise ValueError("path must be relative inside the bundle without '..' or an absolute drive")
    candidate = root.joinpath(*relative.parts)
    cursor = root
    for part in relative.parts:
        cursor /= part
        if cursor.is_symlink():
            raise ValueError("symlink targets are not accepted for bundle-local paths")
    resolved = candidate.resolve()
    if not resolved.is_relative_to(root):
        raise ValueError("resolved path escapes the bundle")
    return candidate


def export_targets(value: Any, label: str = "exports"):
    """Visit nested export conditions/arrays without assuming their runtime choice."""
    if isinstance(value, str):
        yield label, value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from export_targets(item, f"{label}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from export_targets(item, f"{label}[{index}]")


def audit(path: Path, require_built: bool = False) -> dict[str, Any]:
    checks = []
    patch_paths = []

    def add(level: str, code: str, message: str, target: str | None = None):
        check = {"level": level, "code": code, "message": message}
        if target is not None:
            check["path"] = target
        checks.append(check)

    def finish():
        return {
            "ok": not any(item["level"] == "error" for item in checks),
            "path": str(path), "require_built": require_built,
            "patch_paths": patch_paths, "checks": checks,
            "limitations": list(LIMITATIONS),
        }

    try:
        root = path.expanduser().resolve()
        if not root.is_dir():
            raise ValueError("bundle path is not an existing directory")
        manifest_path = safe_local_path(root, "package.json")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
        if not isinstance(manifest, dict):
            raise ValueError("package.json must contain a JSON object")
    except (OSError, ValueError) as error:
        add("error", "manifest.invalid", str(error), "package.json")
        return finish()
    add("pass", "manifest.valid", "package.json is a JSON object", "package.json")

    dsh = manifest.get("dsh")
    if not isinstance(dsh, dict):
        add("error", "dsh.invalid", "manifest.dsh must be an object")
        dsh = {}
    if "manifestVersion" in dsh and (
        isinstance(dsh["manifestVersion"], bool) or dsh["manifestVersion"] != 1
    ):
        add("error", "dsh.manifest-version.invalid", "dsh.manifestVersion must be 1 when declared")
    if "profile" in dsh and "bundle" in dsh:
        add("warning", "dsh.profile-and-bundle",
            "Tutorial recommends separate bundle/profile manifests; target manifest types and profile reader accept both. "
            "Static audit does not prove full activation.")
    bundle = dsh.get("bundle")
    if isinstance(bundle, dict) and "platforms" in bundle:
        platforms = bundle["platforms"]
        if (
            not isinstance(platforms, list)
            or not platforms
            or not all(isinstance(item, str) and item in BUNDLE_PLATFORMS for item in platforms)
        ):
            add("error", "bundle.platforms.invalid",
                "dsh.bundle.platforms must be a nonempty list of Node platform names or 'wsl'")
    if isinstance(bundle, dict) and "listedByDefault" in bundle and not isinstance(bundle["listedByDefault"], bool):
        add("error", "bundle.listed-by-default.invalid", "dsh.bundle.listedByDefault must be a boolean when declared")
    patch = bundle.get("patch") if isinstance(bundle, dict) else None
    if isinstance(patch, str) and patch.strip():
        patch_paths.append(patch)
    elif isinstance(patch, list) and all(isinstance(item, str) and item.strip() for item in patch):
        patch_paths.extend(patch)
    else:
        add("error", "bundle.patch.invalid", "dsh.bundle.patch must be a nonempty string or ordered list of nonempty strings")
    for patch_path in patch_paths:
        try:
            local = safe_local_path(root, patch_path)
            if not local.is_file():
                raise ValueError("patch file does not exist or is not a regular file")
        except (OSError, ValueError) as error:
            add("error", "bundle.patch.invalid", str(error), patch_path)
        else:
            add("pass", "bundle.patch.exists", "bundle patch file exists (YAML not parsed)", patch_path)

    engines = manifest.get("engines")
    if not isinstance(engines, dict) or not isinstance(engines.get("dsh"), str) or not engines["dsh"].strip():
        add("warning", "engines.dsh.missing", "engines.dsh is absent; DSH peer compatibility fallback may still be valid")
    elif engines["dsh"].strip().startswith("workspace:"):
        add("error", "engines.dsh.invalid", "engines.dsh cannot use workspace: protocol; declare an explicit SemVer range")
    else:
        add("info", "engines.dsh.unverified", "engines.dsh is declared; range compatibility was not evaluated")

    for section in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
        dependencies = manifest.get(section, {})
        if not isinstance(dependencies, dict):
            add("error", "dependencies.invalid", f"{section} must be an object")
            continue
        for name, spec in dependencies.items():
            if not isinstance(spec, str):
                add("error", "dependency.invalid", f"{section}.{name} must be a string")
                continue
            for protocol in ("workspace:", "file:", "link:"):
                if not spec.startswith(protocol):
                    continue
                remainder = spec[len(protocol):]
                # Named workspace ranges are not filesystem targets; packaging
                # normally rewrites them, which only the packed artifact proves.
                if protocol == "workspace:" and not (
                    remainder.startswith((".", "/", "\\")) or PureWindowsPath(remainder).drive
                ):
                    add("warning", "dependency.workspace.unverified", f"{section}.{name}: workspace range needs packed-artifact verification")
                    break
                try:
                    safe_local_path(root, remainder)
                except (OSError, ValueError) as error:
                    add("error", "dependency.path.invalid", f"{section}.{name}: {error}", spec)
                else:
                    add("warning", "dependency.local.unverified", f"{section}.{name}: local dependency is inside bundle; packed availability is unverified", spec)
                break

    targets = [(key, manifest[key]) for key in ("main", "types") if key in manifest]
    targets.extend(export_targets(manifest.get("exports")))
    for label, target in targets:
        if not isinstance(target, str) or not target.strip():
            add("error", "entry.invalid", f"{label} must be a nonempty string")
            continue
        try:
            local = safe_local_path(root, target)
        except (OSError, ValueError) as error:
            add("error", "entry.path.invalid", f"{label}: {error}", target)
            continue
        if "*" in target:
            # Only '*' is a Node export substitution; brackets stay literal.
            pattern = glob.escape(target.replace("\\", "/")).replace("[*]", "*")
            matches = []
            for match in root.glob(pattern):
                try:
                    safe_local_path(root, match.relative_to(root).as_posix())
                except (OSError, ValueError) as error:
                    add("error", "entry.path.invalid", f"{label}: {error}", str(match))
                else:
                    if match.is_file():
                        matches.append(match)
            if not matches:
                add("error" if require_built else "warning", "entry.missing", f"{label} pattern has no built files", target)
            else:
                add("pass", "entry.pattern.exists", f"{label} pattern matches {len(matches)} file(s)", target)
            add("warning", "entry.pattern.unverified", f"{label}: pattern coverage still requires packed-artifact review", target)
        elif local.is_file():
            add("pass", "entry.exists", f"{label} target exists", target)
        else:
            add("error" if require_built else "warning", "entry.missing", f"{label} target is missing; build before packaging", target)
    return finish()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="bundle directory containing package.json")
    parser.add_argument("--require-built", action="store_true", help="missing main/types/exports files are errors")
    parser.add_argument("--json", action="store_true", help="emit one machine-readable JSON report")
    args = parser.parse_args(argv)
    report = audit(args.path, args.require_built)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"{'PASS' if report['ok'] else 'FAIL'}: {report['path']}")
        for item in report["checks"]:
            target = f" ({item['path']})" if "path" in item else ""
            print(f"[{item['level']}] {item['code']}: {item['message']}{target}")
        print("Limitations:")
        for limitation in report["limitations"]:
            print(f"- {limitation}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
