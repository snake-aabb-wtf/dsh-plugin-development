"""Behavior tests for the standalone helper CLIs; stdlib only."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SKILL_ROOT = Path(__file__).resolve().parents[1]
VERSIONS = {
    "dsh": "^0.3.0-rc.4",
    "node": "^24.22.3 || >=26.13.1",
    "@deepseek-ai/cordis": "~4.2.1",
    "@deepseek-ai/dsh-tools": "0.3.0-rc.4",
    "@deepseek-ai/schemastery": "~3.20.1",
    "typescript": "6.0.3",
}


class CliTestCase(unittest.TestCase):
    def setUp(self):
        # Keep fixtures in the caller's workspace; managed Windows may expose
        # a default TEMP whose children cannot be accessed by this sandbox.
        temp_parent = Path(os.environ.get("DSH_SKILL_TEST_TMP", str(Path.cwd() / "work"))).resolve()
        temp_parent.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix="dsh-helper-test-", dir=temp_parent)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.skill = self.root / "skill fixture"
        (self.skill / "scripts").mkdir(parents=True)
        for name in ("scaffold.py", "audit_bundle.py"):
            source = SKILL_ROOT / "scripts" / name
            if source.exists():
                shutil.copy2(source, self.skill / "scripts" / name)

    def run_tool(self, name, *args):
        return subprocess.run(
            [sys.executable, str(self.skill / "scripts" / name), *map(str, args)],
            capture_output=True, text=True, encoding="utf-8", timeout=20,
        )

    def write_json(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


class ScaffoldTests(CliTestCase):
    def setUp(self):
        super().setUp()
        self.template = self.skill / "assets" / "tool-plugin"
        (self.template / "src").mkdir(parents=True)
        (self.template / "src" / "index.ts").write_text(
            'export const name = "__PLUGIN_ID__"\n', encoding="utf-8"
        )
        (self.template / "package.json").write_text(json.dumps({
            "name": "__PACKAGE_NAME__",
            "engines": {"node": "__NODE_RANGE__", "dsh": "__DSH_RANGE__"},
            "dependencies": {
                "@deepseek-ai/cordis": "__CORDIS_VERSION__",
                "@deepseek-ai/dsh-tools": "__TOOLS_VERSION__",
                "@deepseek-ai/schemastery": "__SCHEMASTERY_VERSION__",
            },
            "devDependencies": {"typescript": "__TYPESCRIPT_VERSION__"},
        }), encoding="utf-8")
        (self.template / "cordis.local.yml").write_text(
            '- insert:\n    - id: __PLUGIN_ID__\n      name: __ENTRY_ABSOLUTE_JSON__\n',
            encoding="utf-8",
        )
        self.versions = self.root / "versions.json"
        self.write_json(self.versions, VERSIONS)
        self.output = self.root / "插件 空格" / "output"

    def scaffold(self, *extra, name="@acme/hello-tool", versions=True):
        args = ["--name", name, "--output", self.output]
        if versions:
            args.extend(["--versions", self.versions])
        return self.run_tool("scaffold.py", *args, *extra)

    def test_scoped_name_and_unicode_path_render_all_values(self):
        result = self.scaffold()
        self.assertEqual(result.returncode, 0, result.stderr)
        package = json.loads((self.output / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(package["name"], "@acme/hello-tool")
        self.assertEqual(package["engines"], {"node": "^24.22.3 || >=26.13.1", "dsh": "^0.3.0-rc.4"})
        self.assertEqual(package["dependencies"]["@deepseek-ai/cordis"], "~4.2.1")
        source = (self.output / "src" / "index.ts").read_text(encoding="utf-8")
        self.assertIn('"acme-hello-tool"', source)
        overlay = (self.output / "cordis.local.yml").read_text(encoding="utf-8")
        entry_json = overlay.split("name: ", 1)[1].strip()
        self.assertEqual(json.loads(entry_json), (self.output / "src" / "index.ts").as_posix())
        self.assertFalse(any("__" in path.read_text(encoding="utf-8")
                             for path in self.output.rglob("*") if path.is_file()))

    def test_unscoped_name_works(self):
        result = self.scaffold(name="acme-hello")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"acme-hello"', (self.output / "src" / "index.ts").read_text())

    def test_existing_output_is_never_overwritten(self):
        self.output.mkdir(parents=True)
        marker = self.output / "keep.txt"
        marker.write_text("keep", encoding="utf-8")
        result = self.scaffold()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("exist", result.stderr.lower())
        self.assertEqual(marker.read_text(), "keep")
        self.assertEqual(list(self.output.iterdir()), [marker])

    def test_existing_empty_output_is_refused(self):
        self.output.mkdir(parents=True)
        result = self.scaffold()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("exist", result.stderr.lower())
        self.assertEqual(list(self.output.iterdir()), [])

    def test_missing_versions_argument_creates_nothing(self):
        result = self.scaffold(versions=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--versions", result.stderr)
        self.assertFalse(self.output.parent.exists())

    def test_invalid_names_create_nothing(self):
        for name in ("", "Upper", "two words", "../bad", "@scope", "@/bad", "@s/.bad", "a/b", "_bad"):
            with self.subTest(name=name):
                result = self.scaffold(name=name)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("name", result.stderr.lower())
                self.assertFalse(self.output.parent.exists())

    def test_bundled_versions_example_is_accepted(self):
        example = SKILL_ROOT / "assets" / "versions.example.json"
        expected = json.loads(example.read_text(encoding="utf-8-sig"))
        result = self.run_tool(
            "scaffold.py", "--name", "dsh-example-check", "--output", self.output, "--versions", example,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        package = json.loads((self.output / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(package["engines"], {"node": expected["node"], "dsh": expected["dsh"]})
        self.assertEqual(package["dependencies"]["@deepseek-ai/cordis"], expected["@deepseek-ai/cordis"])
        self.assertEqual(package["dependencies"]["@deepseek-ai/dsh-tools"], expected["@deepseek-ai/dsh-tools"])
        self.assertEqual(package["dependencies"]["@deepseek-ai/schemastery"], expected["@deepseek-ai/schemastery"])
        self.assertEqual(package["devDependencies"]["typescript"], expected["typescript"])

    def test_invalid_version_values_create_nothing(self):
        for value in (
            "", "latest", "workspace:^", "file:../dep", "link:../dep",
            "*", "1.x", "1.*", "^24.22.3 || *", "24.x || >=26.13.1", "^24.22.3 || latest",
            '1.0.0"', "1.0.0\n",
        ):
            with self.subTest(value=value):
                invalid = dict(VERSIONS, typescript=value)
                self.write_json(self.versions, invalid)
                result = self.scaffold()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("version", result.stderr.lower())
                self.assertFalse(self.output.parent.exists())

    def test_missing_version_key_creates_nothing(self):
        invalid = dict(VERSIONS)
        del invalid["@deepseek-ai/cordis"]
        self.write_json(self.versions, invalid)
        result = self.scaffold()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("@deepseek-ai/cordis", result.stderr)
        self.assertFalse(self.output.parent.exists())

    def test_malformed_versions_creates_nothing(self):
        self.versions.write_text("{", encoding="utf-8")
        result = self.scaffold()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("version", result.stderr.lower())
        self.assertFalse(self.output.parent.exists())

    def test_unknown_template_token_creates_nothing(self):
        (self.template / "extra.txt").write_text("__UNKNOWN_TOKEN__", encoding="utf-8")
        result = self.scaffold()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("token", result.stderr.lower())
        self.assertFalse(self.output.parent.exists())


class AuditTests(CliTestCase):
    def setUp(self):
        super().setUp()
        self.bundle = self.root / "包 空格"
        self.bundle.mkdir()
        self.manifest = {
            "name": "@acme/demo", "version": "1.0.0",
            "engines": {"dsh": "^0.3.0-rc.4"},
            "dsh": {"bundle": {"patch": "./cordis.patch.yml"}},
        }
        (self.bundle / "cordis.patch.yml").write_text("- insert: []\n", encoding="utf-8")
        self.save_manifest()

    def save_manifest(self):
        self.write_json(self.bundle / "package.json", self.manifest)

    def audit(self, *extra):
        result = self.run_tool("audit_bundle.py", self.bundle, "--json", *extra)
        self.assertTrue(result.stdout.strip(), result.stderr)
        return result, json.loads(result.stdout)

    @staticmethod
    def errors(report):
        return [item for item in report["checks"] if item["level"] == "error"]

    def test_valid_bundle_reports_scope_and_does_not_write(self):
        before = {path.relative_to(self.bundle): path.read_bytes()
                  for path in self.bundle.rglob("*") if path.is_file()}
        result, report = self.audit()
        self.assertEqual(result.returncode, 0, report)
        self.assertTrue(report["ok"])
        self.assertEqual(report["patch_paths"], ["./cordis.patch.yml"])
        self.assertTrue(report["limitations"])
        after = {path.relative_to(self.bundle): path.read_bytes()
                 for path in self.bundle.rglob("*") if path.is_file()}
        self.assertEqual(before, after)

    def test_malformed_manifest_is_json_error(self):
        (self.bundle / "package.json").write_text("{", encoding="utf-8")
        result, report = self.audit()
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(self.errors(report))

    def test_manifest_must_be_mapping(self):
        self.write_json(self.bundle / "package.json", [])
        result, report = self.audit()
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(self.errors(report))

    def test_missing_patch_file_is_error(self):
        (self.bundle / "cordis.patch.yml").unlink()
        result, report = self.audit()
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(self.errors(report))

    def test_patch_rejects_blank_and_malformed_values(self):
        for patch in (None, "", " \t", 3, False, {}, [""], [" \t"], [3],
                      [None], [False], [{}], [[]], ["./cordis.patch.yml", 3]):
            with self.subTest(patch=patch):
                self.manifest["dsh"]["bundle"]["patch"] = patch
                self.save_manifest()
                result, report = self.audit()
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(any(item["code"] == "bundle.patch.invalid"
                                    for item in self.errors(report)))

    def test_missing_patch_declaration_is_error(self):
        del self.manifest["dsh"]["bundle"]["patch"]
        self.save_manifest()
        result, report = self.audit()
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(any(item["code"] == "bundle.patch.invalid"
                            for item in self.errors(report)))

    def test_empty_patch_list_is_valid_and_does_not_write(self):
        self.manifest["dsh"]["bundle"]["patch"] = []
        self.save_manifest()
        (self.bundle / "cordis.patch.yml").unlink()
        before = {path.relative_to(self.bundle): path.read_bytes() if path.is_file() else None
                  for path in self.bundle.rglob("*")}
        result, report = self.audit("--require-built")
        self.assertEqual(result.returncode, 0, report)
        self.assertTrue(report["ok"])
        self.assertEqual(report["patch_paths"], [])
        self.assertEqual(self.errors(report), [])
        after = {path.relative_to(self.bundle): path.read_bytes() if path.is_file() else None
                 for path in self.bundle.rglob("*")}
        self.assertEqual(before, after)

    def test_patch_list_preserves_declared_order(self):
        (self.bundle / "second.yml").write_text("[]", encoding="utf-8")
        self.manifest["dsh"]["bundle"]["patch"] = ["./second.yml", "./cordis.patch.yml"]
        self.save_manifest()
        result, report = self.audit()
        self.assertEqual(result.returncode, 0, report)
        self.assertEqual(report["patch_paths"], ["./second.yml", "./cordis.patch.yml"])

    def test_profile_and_bundle_can_coexist(self):
        self.manifest["dsh"]["profile"] = {"bundles": []}
        self.save_manifest()
        result, report = self.audit()
        self.assertEqual(result.returncode, 0, report)
        self.assertTrue(report["ok"])
        self.assertEqual(report["patch_paths"], ["./cordis.patch.yml"])
        self.assertEqual(self.errors(report), [])

    def test_combined_roles_still_reject_invalid_patch(self):
        self.manifest["dsh"]["profile"] = {"bundles": []}
        for patch in (None, ["./cordis.patch.yml", 3], "../outside.yml"):
            with self.subTest(patch=patch):
                self.manifest["dsh"]["bundle"]["patch"] = patch
                self.save_manifest()
                result, report = self.audit()
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(report["ok"])
                self.assertTrue(any(item["code"] == "bundle.patch.invalid"
                                    for item in self.errors(report)))

    def test_peer_fallback_without_engines_dsh_is_warning(self):
        del self.manifest["engines"]
        self.manifest["peerDependencies"] = {"@deepseek-ai/cordis": "~4.2.1"}
        self.save_manifest()
        result, report = self.audit()
        self.assertEqual(result.returncode, 0, report)
        self.assertTrue(any(item["level"] == "warning" for item in report["checks"]))

    def test_workspace_engines_dsh_is_error(self):
        self.manifest["engines"] = {"dsh": "workspace:^"}
        self.save_manifest()
        result, report = self.audit()
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(any(item["code"] == "engines.dsh.invalid" for item in self.errors(report)))

    def test_bundle_platforms_and_manifest_version_validation(self):
        self.manifest["dsh"]["manifestVersion"] = 1
        self.manifest["dsh"]["bundle"]["platforms"] = ["linux", "win32", "wsl"]
        self.manifest["dsh"]["bundle"]["listedByDefault"] = False
        self.save_manifest()
        result, report = self.audit()
        self.assertEqual(result.returncode, 0, report)
        self.assertEqual(self.errors(report), [])

        for bad_platforms in ([], "linux", ["plan9"]):
            with self.subTest(platforms=bad_platforms):
                self.manifest["dsh"]["bundle"]["platforms"] = bad_platforms
                self.save_manifest()
                result, report = self.audit()
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(any(item["code"] == "bundle.platforms.invalid" for item in self.errors(report)))

        self.manifest["dsh"]["bundle"]["platforms"] = ["linux"]
        self.manifest["dsh"]["bundle"]["listedByDefault"] = "no"
        self.save_manifest()
        result, report = self.audit()
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(any(item["code"] == "bundle.listed-by-default.invalid" for item in self.errors(report)))

        self.manifest["dsh"]["bundle"]["listedByDefault"] = True
        for bad_version in (2, True, "1"):
            with self.subTest(manifestVersion=bad_version):
                self.manifest["dsh"]["manifestVersion"] = bad_version
                self.save_manifest()
                result, report = self.audit()
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(any(item["code"] == "dsh.manifest-version.invalid" for item in self.errors(report)))

    def test_missing_entry_targets_warn_until_require_built(self):
        self.manifest.update(main="./lib/index.js", types="./lib/index.d.ts",
                             exports={".": {"import": "./lib/index.js", "types": "./lib/index.d.ts"}})
        self.save_manifest()
        result, report = self.audit()
        self.assertEqual(result.returncode, 0, report)
        self.assertTrue(any(item["level"] == "warning" for item in report["checks"]))
        result, report = self.audit("--require-built")
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(self.errors(report))

    def test_built_entries_pass_required_check(self):
        (self.bundle / "lib").mkdir()
        (self.bundle / "lib" / "index.js").write_text("export {}", encoding="utf-8")
        self.manifest.update(main="./lib/index.js", exports={".": "./lib/index.js"})
        self.save_manifest()
        result, report = self.audit("--require-built")
        self.assertEqual(result.returncode, 0, report)

    def test_export_pattern_requires_at_least_one_built_file(self):
        self.manifest["exports"] = {"./*": "./lib/*.js"}
        self.save_manifest()
        result, report = self.audit("--require-built")
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(self.errors(report))
        (self.bundle / "lib").mkdir()
        (self.bundle / "lib" / "one.js").write_text("export {}", encoding="utf-8")
        result, report = self.audit("--require-built")
        self.assertEqual(result.returncode, 0, report)

    def test_patch_escape_paths_are_always_errors(self):
        for patch in ("../outside.yml", "a/../../outside.yml", "C:/outside.yml", "/outside.yml", "..\\outside.yml"):
            with self.subTest(patch=patch):
                self.manifest["dsh"]["bundle"]["patch"] = patch
                self.save_manifest()
                result, report = self.audit()
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(self.errors(report))

    def test_export_escape_is_error_even_without_require_built(self):
        self.manifest["exports"] = {".": "../outside.js"}
        self.save_manifest()
        result, report = self.audit()
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(self.errors(report))

    def test_out_of_tree_workspace_dependency_is_error(self):
        self.manifest["devDependencies"] = {"other": "workspace:../other"}
        self.save_manifest()
        result, report = self.audit()
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(self.errors(report))

    def test_in_tree_workspace_dependency_is_only_warning(self):
        (self.bundle / "local").mkdir()
        self.manifest["dependencies"] = {"other": "workspace:./local"}
        self.save_manifest()
        result, report = self.audit()
        self.assertEqual(result.returncode, 0, report)
        self.assertTrue(any(item["level"] == "warning" for item in report["checks"]))

    def test_symlink_patch_escape_is_error(self):
        outside = self.root / "outside.yml"
        outside.write_text("[]", encoding="utf-8")
        link = self.bundle / "linked.yml"
        try:
            link.symlink_to(outside)
        except (OSError, NotImplementedError) as error:
            self.skipTest(f"symlinks unavailable: {error}")
        self.manifest["dsh"]["bundle"]["patch"] = "./linked.yml"
        self.save_manifest()
        result, report = self.audit()
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(self.errors(report))


if __name__ == "__main__":
    unittest.main()
