import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[1]
FISH = shutil.which("fish")


@unittest.skipUnless(FISH and shutil.which("git"), "需要 fish 和 git")
class CommandLibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="fish-cmds-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.project = self.base / "project with spaces"
        self.project.mkdir()
        subprocess.run(
            ["git", "init", "-q", str(self.project)], check=True, timeout=10
        )
        self.subdir = self.project / "nested"
        self.subdir.mkdir()
        self.config = self.base / "config with spaces"
        self.bin = self.base / "bin"
        self.bin.mkdir()
        self.trace = self.base / "trace.jsonl"
        self.plan = self.base / "plan.json"
        self.plan.write_text("[]")
        self.env = dict(
            os.environ,
            PATH=str(self.bin) + os.pathsep + os.environ["PATH"],
            XDG_CONFIG_HOME=str(self.config),
            PC_TRACE=str(self.trace),
            PC_PLAN=str(self.plan),
            PC_SOURCE=str(REPO / "functions/pc.fish"),
            EDITOR="pc-test-editor --wait",
        )
        self.executable("fzf", '''
import json, os, sys
from pathlib import Path
plan_file = Path(os.environ["PC_PLAN"])
plan = json.loads(plan_file.read_text())
action = plan.pop(0) if plan else {}
plan_file.write_text(json.dumps(plan))
rows = [row for row in sys.stdin.read().splitlines() if row]
with open(os.environ["PC_TRACE"], "a") as trace:
    trace.write(json.dumps({"args": sys.argv[1:], "rows": rows}) + "\\n")
if "exit" in action:
    sys.exit(action["exit"])
if "--expect=ctrl-g" in sys.argv:
    print(action.get("key", ""))
if rows:
    print(rows[0])
else:
    sys.exit(1)
''')
        self.executable("pc-test-editor", '''
import json, os, sys
with open(os.environ["PC_TRACE"], "a") as trace:
    trace.write(json.dumps({"editor": sys.argv[1:]}) + "\\n")
sys.exit(int(os.environ.get("PC_EDITOR_STATUS", "0")))
''')

    def executable(self, name, body):
        import sys

        script = self.bin / name
        script.write_text(f"#!{sys.executable}\n" + body)
        script.chmod(0o755)

    def library(self, scope, contents):
        if scope == "global":
            path = self.config / "project-commands/global.tsv"
        else:
            root = self.project.resolve()
            path = self.config / f"project-commands{root}/commands.tsv"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents)
        return path

    def run_pc(self, args="", cwd=None, plan=None):
        self.plan.write_text(json.dumps(plan or []))
        return subprocess.run(
            [FISH, "--no-config", "-c", '''
source "$PC_SOURCE"
function commandline
    if test "$argv[1]" = -r
        printf 'INSERT:%s\\n' "$argv[3]"
    end
end
pc ''' + args],
            cwd=cwd or self.base,
            env=self.env,
            text=True,
            capture_output=True,
            timeout=10,
        )

    def traces(self):
        return [json.loads(row) for row in self.trace.read_text().splitlines()]

    def test_outside_project_defaults_to_global(self):
        self.library("global", "磁盘\tdf -h\n")
        result = self.run_pc()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "INSERT:df -h\n")
        self.assertNotIn("--expect=ctrl-g", self.traces()[0]["args"])

    def test_nested_project_defaults_to_existing_project_path(self):
        self.library("global", "全局\techo global\n")
        self.library("project", "项目\techo project\n")
        result = self.run_pc(cwd=self.subdir)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "INSERT:echo project\n")

    def test_explicit_global_in_project(self):
        self.library("global", "全局\techo global\n")
        result = self.run_pc("--global", cwd=self.project)
        self.assertEqual(result.stdout, "INSERT:echo global\n")

    def test_switch_project_to_global(self):
        self.library("project", "项目\techo project\n")
        self.library("global", "全局\techo global\n")
        result = self.run_pc(cwd=self.project, plan=[{"key": "ctrl-g"}, {}])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "INSERT:echo global\n")
        self.assertEqual(len(self.traces()), 2)

    def test_switch_global_to_project(self):
        self.library("project", "项目\techo project\n")
        result = self.run_pc("-g", cwd=self.project, plan=[{"key": "ctrl-g"}, {}])
        self.assertEqual(result.stdout, "INSERT:echo project\n")

    def test_empty_project_can_switch_to_global(self):
        self.library("global", "全局\techo global\n")
        result = self.run_pc(cwd=self.project, plan=[{"key": "ctrl-g"}, {}])
        self.assertEqual(result.stdout, "INSERT:echo global\n")
        self.assertEqual(self.traces()[0]["rows"], [])

    def test_switch_back_and_reopening_resets_default(self):
        self.library("project", "项目\techo project\n")
        self.library("global", "全局\techo global\n")
        result = self.run_pc(cwd=self.project, plan=[{"key": "ctrl-g"}] * 2 + [{}])
        self.assertEqual(result.stdout, "INSERT:echo project\n")
        result = self.run_pc(cwd=self.project, plan=[{"key": "ctrl-g"}, {}])
        self.assertEqual(result.stdout, "INSERT:echo global\n")
        result = self.run_pc(cwd=self.project)
        self.assertEqual(result.stdout, "INSERT:echo project\n")

    def test_invalid_rows_filtered_and_command_preserved(self):
        self.library("global", "missing separator\n\tno name\nblank\t  \n有效\techo 'a b'; printf '\\t'\tend\n")
        result = self.run_pc()
        self.assertEqual(result.stdout, "INSERT:echo 'a b'; printf '\\t'\tend\n")
        self.assertEqual(len(self.traces()[0]["rows"]), 1)

    def test_cancel_does_not_insert(self):
        result = self.run_pc(plan=[{"exit": 130}])
        self.assertEqual(result.returncode, 130)
        self.assertEqual(result.stdout, "")

    def test_empty_library_cancel_does_not_create_files(self):
        result = self.run_pc(plan=[{"exit": 130}])
        self.assertEqual(result.returncode, 130)
        self.assertFalse((self.config / "project-commands").exists())

    def test_project_outside_git_fails(self):
        result = self.run_pc("--project")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Git", result.stderr)
        self.assertFalse(self.trace.exists())

    def test_edit_global_creates_directory_and_passes_editor_args(self):
        result = self.run_pc("-g -e", cwd=self.project)
        self.assertEqual(result.returncode, 0, result.stderr)
        target = self.config / "project-commands/global.tsv"
        self.assertTrue(target.parent.is_dir())
        self.assertEqual(self.traces(), [{"editor": ["--wait", str(target)]}])

    def test_edit_project_preserves_existing_library(self):
        target = self.library("project", "项目\techo project\n")
        result = self.run_pc("--edit", cwd=self.subdir)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.traces()[0]["editor"], ["--wait", str(target)])
        self.assertEqual(target.read_text(), "项目\techo project\n")

    def test_editor_exit_status_propagates(self):
        self.env["PC_EDITOR_STATUS"] = "7"
        self.assertEqual(self.run_pc("-e").returncode, 7)

    def test_empty_xdg_uses_home_config(self):
        self.env["XDG_CONFIG_HOME"] = ""
        self.env["HOME"] = str(self.base)
        result = self.run_pc("-e")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.traces()[0]["editor"][-1], str(self.base / ".config/project-commands/global.tsv"))

    def test_conflicting_and_unknown_flags_rejected(self):
        for args in ("--global --project", "--unknown", "unexpected"):
            with self.subTest(args=args):
                self.assertEqual(self.run_pc(args).returncode, 2)

    def test_help_has_no_side_effects(self):
        result = self.run_pc("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Ctrl-G", result.stdout)
        self.assertFalse(self.trace.exists())
        self.assertFalse((self.config / "project-commands").exists())


if __name__ == "__main__":
    unittest.main()
