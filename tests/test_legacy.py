"""Offline checks for release routing and standalone historical developer kits."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
LEGACY = ROOT / "legacy"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def cli(script, *args):
    return subprocess.run([sys.executable, str(script), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8", timeout=60)


class LegacyTests(unittest.TestCase):
    def setUp(self):
        parent = Path(os.environ.get("DSH_SKILL_TEST_TMP", Path.cwd() / "work"))
        parent.mkdir(parents=True, exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=parent)
        self.addCleanup(tmp.cleanup)
        self.temp = Path(tmp.name).resolve()
        self.versions = read(LEGACY / "index.json")["versions"]
        self.current = read(ROOT / "assets/baseline.json")["version"]

    def test_complete_independent_snapshots(self):
        self.assertTrue({"0.2.2-rc.5", "0.3.0-rc.1", "0.3.0-rc.2", "0.3.0-rc.3"} <= self.versions.keys())
        self.assertEqual(set(self.versions), {p.name for p in LEGACY.iterdir() if p.is_dir()})
        self.assertNotIn(self.current, self.versions)
        for version, entry in self.versions.items():
            with self.subTest(version=version):
                kit = LEGACY / version
                self.assertEqual(entry["guide"], f"{version}/GUIDE.md")
                self.assertFalse(list(kit.rglob("SKILL.md")))
                self.assertTrue(read(kit / "evals/evals.json")["evals"])
                base = read(kit / "assets/baseline.json")
                deps = read(kit / "assets/versions.example.json")
                self.assertEqual(base["version"], version)
                self.assertEqual(entry["releaseTag"], f"dsh-v{version}")
                self.assertEqual(base["releaseTag"], entry["releaseTag"])
                self.assertRegex(entry["commit"], r"^[0-9a-f]{40}$")
                self.assertEqual(base["commit"], entry["commit"])
                self.assertEqual(base["dshRange"], deps["dsh"])
                self.assertEqual(base["nodeRange"], deps["node"])
                self.assertEqual(deps["@deepseek-ai/dsh-tools"], version)
                for name in ("GUIDE.md", "CHANGELOG.md", "tests/test_tools.py", "tests/source_contracts.test.mjs",
                             "assets/tool-plugin/tests/plugin.test.mjs", "assets/tool-plugin/tsconfig.json"):
                    self.assertTrue((kit / name).is_file(), name)
                for topic in ("basics-config", "tools", "tool-advanced", "runtime", "services-events",
                              "advanced-patterns", "packaging", "profile-integration", "verification",
                              "sources-and-versions"):
                    self.assertTrue((kit / f"references/{topic}.md").is_file(), topic)
                for doc in kit.rglob("*.md"):
                    text = re.sub(r"```.*?```|`[^`\n]+`", "", doc.read_text(encoding="utf-8"), flags=re.S)
                    for link in re.findall(r"\]\(([^)]+)\)", text):
                        if "://" not in link and not link.startswith("#"):
                            target = (doc.parent / link.split("#")[0]).resolve()
                            self.assertTrue(target.is_relative_to(kit.resolve()) and target.is_file(), (doc, link))

    def test_target_and_standalone_generation(self):
        for version in [*self.versions, self.current]:
            with self.subTest(version=version):
                source = ROOT if version == self.current else LEGACY / version
                output = self.temp / version / "工程 demo"
                options = ["--name", "@example/demo", "--output", output]
                generated = cli(ROOT / "scripts/scaffold.py", *options, "--target", version)
                self.assertEqual(generated.returncode, 0, generated.stderr)
                deps = read(source / "assets/versions.example.json")
                package = read(output / "package.json")
                self.assertEqual(package["engines"], {"dsh": deps["dsh"], "node": deps["node"]})
                self.assertEqual(package["peerDependencies"]["@deepseek-ai/dsh-tools"], version)
                if source == ROOT:
                    continue
                kit = self.temp / version / "standalone"
                shutil.copytree(source, kit)
                direct = self.temp / version / "direct"
                result = cli(kit / "scripts/scaffold.py", "--name", "@example/demo", "--output", direct,
                             "--versions", kit / "assets/versions.example.json")
                self.assertEqual(result.returncode, 0, result.stderr)
                for file in direct.rglob("*"):
                    if file.is_file() and file.name != "cordis.local.yml":
                        self.assertEqual(file.read_bytes(), (output / file.relative_to(direct)).read_bytes())
                audit = cli(kit / "scripts/audit_bundle.py", direct, "--json")
                self.assertEqual(audit.returncode, 0, audit.stderr)
                self.assertTrue(json.loads(audit.stdout)["ok"])

    def test_invalid_target_never_falls_back(self):
        output = self.temp / "unknown"
        for args in (["--target", "0.0.1-rc.90"], ["--target", "../0.3.0-rc.1"],
                     ["--target", self.current, "--versions", ROOT / "assets/versions.example.json"]):
            result = cli(ROOT / "scripts/scaffold.py", "--name", "demo", "--output", output, *args)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(output.exists())

    def test_archive_preview_write_and_refuse_overwrite(self):
        repo = self.temp / "repo"
        shutil.copytree(ROOT, repo, ignore=shutil.ignore_patterns(".git", "work", "__pycache__", "legacy"))
        (repo / "legacy").mkdir()
        index = repo / "legacy/index.json"
        index.write_text('{"versions": {}}', encoding="utf-8")
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        subprocess.run(["git", "-C", str(repo), "add", "."], check=True, capture_output=True)
        notes = self.temp / "notes.md"
        notes.write_text("# Release notes", encoding="utf-8")
        args = [repo / "scripts/sync_rc.py", "archive", "--notes", notes]
        target = repo / "legacy" / self.current
        preview = cli(*args)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertFalse(target.exists())
        self.assertEqual(read(index)["versions"], {})
        result = cli(*args, "--write")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(self.current, read(index)["versions"])
        self.assertFalse((target / "SKILL.md").exists())
        self.assertNotIn("legacy/index.json", (target / "GUIDE.md").read_text(encoding="utf-8"))
        self.assertTrue((target / "assets/tool-plugin/src/index.ts").is_file())
        self.assertFalse((target / "legacy").exists())
        notes.write_text("changed", encoding="utf-8")
        self.assertNotEqual(cli(*args, "--write").returncode, 0)
        self.assertEqual((target / "CHANGELOG.md").read_text(encoding="utf-8").strip(), "# Release notes")
