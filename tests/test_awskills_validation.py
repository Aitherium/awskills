"""Validation suite for the awskills repository.

Checks every published skill, bundled hook, script, tool, and manifest:
- Exact 1:1 byte-identical parity between flat ``skills/<name>.md`` and
  agentskills.io / Hermes tap ``skills/<name>/SKILL.md``.
- Frontmatter conformance (``HT001``–``HT004`` via ``tools/check_hermes_tap.py``).
- Zero broken relative markdown links across skills, README, codex, and hooks.
- Zero forbidden PyPI dependency-confusion names (``pip install awsh``,
  ``pip install awflow``, ``pip install awsync``, ``pip install aither-adk``)
  and zero ``import awdk`` / ``from awdk`` module-name traps.
- Zero retired domains, MCP-as-Genesis URL mistakes, hardcoded ``localhost:8001``
  Genesis defaults, owner-infra/monorepo leaks, secrets, or PowerShell doubled-quote
  markdown corruption.
- Syntax & self-test verification for all Python, shell, JS, PowerShell, JSON, and
  YAML artifacts, plus a live isolated test of ``scripts/install-awskills.sh``.
"""

from __future__ import annotations

import json
import os
import py_compile
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILLS_DIR = REPO_ROOT / "skills"
TOOLS_DIR = REPO_ROOT / "tools"
SCRIPTS_DIR = REPO_ROOT / "scripts"
HOOKS_DIR = REPO_ROOT / "hooks"
CODEX_DIR = REPO_ROOT / "codex"

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".ruff_cache", ".venv", "venv"}
BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".woff", ".woff2"}

FORBIDDEN_PYPI_OR_IMPORT = [
    ("pip-awsh", re.compile(r"pip\s+install[^\n`\"']*\bawsh\b(?!-tui)")),
    ("pip-awflow", re.compile(r"pip\s+install[^\n`\"']*\bawflow\b")),
    ("pip-awsync", re.compile(r"pip\s+install[^\n`\"']*\bawsync\b")),
    ("pip-aither-adk", re.compile(r"pip\s+install[^\n`\"']*\baither-adk\b")),
    ("import-awdk", re.compile(r"(?m)^\s*(?:from|import)\s+awdk\b")),
]

FORBIDDEN_URLS_AND_LEAKS = [
    ("retired-domain", re.compile(r"\b(?:portal|veil|gateway|shadowbroker|get)\.aitherium\.com\b", re.I)),
    ("mcp-as-genesis", re.compile(r"AITHER_GENESIS_URL\s*[:=]\s*[\"']?https?://[^\s\"'`]*(?::8182\b|mcp\.aitherium\.com)")),
    ("localhost-8001", re.compile(r"(?:localhost|127\.0\.0\.1):8001\b")),
    ("monorepo-path", re.compile(r"AitherOS/Library/Data/|AitherOS/external/|AitherOS-Fresh|aitheros-fresh-", re.I)),
    ("owner-lan-ip", re.compile(r"192\.168\.0\.33|192\.168\.1\.112|192\.168\.1\.121|100\.64\.0\.(?:1|2|8|31)\b")),
    ("owner-host", re.compile(r"\b(?:spark\.local|awnix0|desktop-wsl|optiplex|wzns|garg0|tnt_garg)\b", re.I)),
    ("owner-win-path", re.compile(r"(?:C|D):\\(?:AitherOS|aitheros-ui|AitherOS-Data)", re.I)),
    ("secret-token", re.compile(r"\b(?:sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|aither_root_local|xoxb-[0-9]+|AIza[0-9A-Za-z_-]{30,})\b")),
    ("legacy-repo", re.compile(r"Aitherium/(?:AitherConnect|awsh-tui|aither-skills)\b")),
]

DOUBLED_QUOTE_CORRUPTION = re.compile(r"(?:\b(?:you|they|we|it|Hetzner)''(?:ve|ll|re|s)\b|\$''[A-Z0-9_]+''|\bjq\s+'')")


def _iter_repo_text_files():
    self_path = Path(__file__).resolve()
    for path in sorted(REPO_ROOT.rglob("*")):
        if not path.is_file() or any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.resolve() == self_path:
            continue
        if path.suffix.lower() in BINARY_SUFFIXES:
            continue
        yield path


class TestAwskillsRepository(unittest.TestCase):
    def test_flat_and_folder_skills_have_exact_byte_parity(self) -> None:
        flat_files = sorted(p for p in SKILLS_DIR.glob("*.md") if p.name.lower() != "readme.md")
        skill_dirs = sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir())
        self.assertGreater(len(flat_files), 50, "Expected populated skills/ directory")

        flat_names = {p.stem for p in flat_files}
        dir_names = {p.name for p in skill_dirs}
        self.assertEqual(flat_names, dir_names, "Flat skills/*.md and skills/<name>/ dirs diverged")

        drifted: list[str] = []
        for flat in flat_files:
            tap_file = SKILLS_DIR / flat.stem / "SKILL.md"
            if not tap_file.is_file():
                drifted.append(f"{flat.stem}: missing SKILL.md")
            elif tap_file.read_bytes() != flat.read_bytes():
                drifted.append(f"{flat.stem}: SKILL.md bytes differ from {flat.name}")
        self.assertEqual(drifted, [], f"Skill tap parity failures: {drifted}")

    def test_hermes_tap_frontmatter_and_selftest(self) -> None:
        checker = TOOLS_DIR / "check_hermes_tap.py"
        res = subprocess.run(
            [sys.executable, str(checker), str(SKILLS_DIR)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, f"check_hermes_tap failed:\n{res.stdout}\n{res.stderr}")

        st = subprocess.run(
            [sys.executable, str(checker), "--self-test"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(st.returncode, 0, f"check_hermes_tap --self-test failed:\n{st.stdout}\n{st.stderr}")

    def test_zero_broken_relative_markdown_links(self) -> None:
        link_re = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
        targets = [
            REPO_ROOT / "README.md",
            REPO_ROOT / "CONTRIBUTING.md",
            HOOKS_DIR / "README.md",
            CODEX_DIR / "README.md",
        ]
        targets.extend(sorted(CODEX_DIR.rglob("*.md")))
        targets.extend(sorted(SKILLS_DIR.glob("*.md")))

        broken: list[str] = []
        for path in targets:
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            cleaned = re.sub(r"```.*?```", "", text, flags=re.S)
            for match in link_re.finditer(cleaned):
                href = match.group(1).strip().split()[0]
                if href.startswith(("http://", "https://", "mailto:", "#", "file://")):
                    continue
                rel = href.split("#")[0].split("?")[0]
                if not rel:
                    continue
                if not (path.parent / rel).resolve().exists():
                    broken.append(f"{path.relative_to(REPO_ROOT)} -> {href}")
        self.assertEqual(broken, [], f"Broken relative markdown links: {broken}")

    def test_zero_forbidden_pypi_names_or_import_traps(self) -> None:
        violations: list[str] = []
        for path in _iter_repo_text_files():
            if path.parent == SKILLS_DIR and path.suffix == ".md":
                continue  # checked via skills/<name>/SKILL.md (byte-identical)
            text = path.read_text(encoding="utf-8", errors="ignore")
            for label, pat in FORBIDDEN_PYPI_OR_IMPORT:
                for m in pat.finditer(text):
                    ln = text.count("\n", 0, m.start()) + 1
                    violations.append(f"{label} {path.relative_to(REPO_ROOT)}:{ln}: {m.group(0)}")
        self.assertEqual(violations, [], f"Forbidden PyPI/import trap(s): {violations}")

    def test_zero_retired_domains_secrets_or_internal_leaks(self) -> None:
        violations: list[str] = []
        for path in _iter_repo_text_files():
            if path.parent == SKILLS_DIR and path.suffix == ".md":
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for label, pat in FORBIDDEN_URLS_AND_LEAKS:
                for m in pat.finditer(text):
                    ln = text.count("\n", 0, m.start()) + 1
                    violations.append(f"{label} {path.relative_to(REPO_ROOT)}:{ln}: {m.group(0)}")
            if path.suffix == ".md":
                for m in DOUBLED_QUOTE_CORRUPTION.finditer(text):
                    ln = text.count("\n", 0, m.start()) + 1
                    violations.append(f"doubled-quote {path.relative_to(REPO_ROOT)}:{ln}: {m.group(0)}")
        self.assertEqual(violations, [], f"URL/leak/corruption violations: {violations}")

    def test_manifests_yaml_and_license_parity(self) -> None:
        plugin = json.loads((REPO_ROOT / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(plugin.get("name"), "awskills")
        self.assertEqual(plugin.get("license"), "LicenseRef-MITNC-1.0")

        license_text = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("LicenseRef-MITNC-1.0", license_text)

        manifest = json.loads((REPO_ROOT / "docs" / "aither-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest.get("name"), "awskills")

        import yaml

        journey = yaml.safe_load((CODEX_DIR / "journey.yaml").read_text(encoding="utf-8"))
        self.assertIsInstance(journey, dict)
        self.assertIn("chapters", journey)
        self.assertGreaterEqual(len(journey["chapters"]), 10)

    def test_bundled_scripts_syntax_and_pwsh51_compatibility(self) -> None:
        for py_file in sorted(list(HOOKS_DIR.glob("*.py")) + list(TOOLS_DIR.glob("*.py"))):
            py_compile.compile(str(py_file), doraise=True)

        for sh_file in sorted(list(SCRIPTS_DIR.glob("*.sh")) + list(TOOLS_DIR.glob("*.sh"))):
            res = subprocess.run(["bash", "-n", str(sh_file)], capture_output=True, text=True, check=False)
            self.assertEqual(res.returncode, 0, f"bash -n failed on {sh_file.name}: {res.stderr}")

        worker_js = SCRIPTS_DIR / "fallback-worker" / "worker.js"
        if shutil.which("node") and worker_js.is_file():
            res = subprocess.run(["node", "--check", str(worker_js)], capture_output=True, text=True, check=False)
            self.assertEqual(res.returncode, 0, f"node --check failed on worker.js: {res.stderr}")

        pwsh7_ops = re.compile(r"\?\?|\?\.")
        for ps1 in sorted(REPO_ROOT.rglob("*.ps1")):
            if any(part in SKIP_DIRS for part in ps1.parts):
                continue
            text = ps1.read_text(encoding="utf-8", errors="ignore")
            self.assertIsNone(
                pwsh7_ops.search(text),
                f"{ps1.relative_to(REPO_ROOT)} contains PowerShell 7-only null-coalescing/conditional syntax",
            )

    def test_hooks_and_tools_selftests_and_cli_help(self) -> None:
        hooks_res = subprocess.run(
            [sys.executable, str(HOOKS_DIR / "test_hooks.py")],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(hooks_res.returncode, 0, f"hooks/test_hooks.py failed:\n{hooks_res.stdout}\n{hooks_res.stderr}")

        selftest_tools = [
            "check_checker_hygiene.py",
            "check_package_leaks.py",
            "docker-net-doctor.py",
            "find_leaky_releases.py",
            "next_debt_id.py",
            "quantize_model.py",
            "security_lint.py",
            "win-kernel-leak.py",
        ]
        for name in selftest_tools:
            res = subprocess.run(
                [sys.executable, str(TOOLS_DIR / name), "--self-test"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, f"{name} --self-test failed:\n{res.stdout}\n{res.stderr}")

        help_tools = [
            "check_exports.py",
            "discord-agent-bot.py",
            "scaffold-agent-tool.py",
            "security_lint.py",
            "validate_compose_ports.py",
        ]
        for name in help_tools:
            res = subprocess.run(
                [sys.executable, str(TOOLS_DIR / name), "--help"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, f"{name} --help failed:\n{res.stdout}\n{res.stderr}")

    def test_install_awskills_sh_supports_awsh_target_and_guards_missing_args(self) -> None:
        installer = SCRIPTS_DIR / "install-awskills.sh"
        with tempfile.TemporaryDirectory(prefix="awskills-install-test-") as tmp:
            aither_home = Path(tmp) / "aither-home"
            aither_home.mkdir()
            env = dict(os.environ)
            env["HOME"] = tmp
            env["AITHER_HOME"] = str(aither_home)

            # Auto-detects awsh via AITHER_HOME
            listed = subprocess.run(
                ["bash", str(installer), "--list"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(listed.returncode, 0, listed.stderr)
            self.assertIn("awsh", listed.stdout)
            self.assertIn(str(aither_home / "skills"), listed.stdout)

            # Dry-run writes nothing
            dry = subprocess.run(
                ["bash", str(installer), "--dry-run", "--target", "awsh", "--only", "local-inference"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(dry.returncode, 0, dry.stderr)
            dest = aither_home / "skills" / "local-inference" / "SKILL.md"
            self.assertFalse(dest.exists(), "--dry-run must not write files")

            # Real install writes byte-identical SKILL.md
            inst = subprocess.run(
                ["bash", str(installer), "--target", "awsh", "--only", "local-inference"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(inst.returncode, 0, inst.stderr)
            self.assertTrue(dest.is_file())
            self.assertEqual(dest.read_bytes(), (SKILLS_DIR / "local-inference.md").read_bytes())

            # Re-run without --force skips existing file cleanly
            dest.write_text("custom", encoding="utf-8")
            skip = subprocess.run(
                ["bash", str(installer), "--target", "awsh", "--only", "local-inference"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(skip.returncode, 0, skip.stderr)
            self.assertEqual(dest.read_text(encoding="utf-8"), "custom")

            # --force overwrites cleanly
            forced = subprocess.run(
                ["bash", str(installer), "--force", "--target", "awsh", "--only", "local-inference"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(forced.returncode, 0, forced.stderr)
            self.assertEqual(dest.read_bytes(), (SKILLS_DIR / "local-inference.md").read_bytes())

            # Missing flag value fails with clean error message, not set -u crash
            bad = subprocess.run(
                ["bash", str(installer), "--target"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn("--target requires a value", bad.stderr)


if __name__ == "__main__":
    unittest.main()
