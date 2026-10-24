import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import tools  # noqa: E402


class ClassifyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)
        os.makedirs(os.path.join(self.root, "proj", "src"))
        self.roots = [os.path.join(self.root, "proj")]
        self.cwd = self.roots[0]

    def tearDown(self):
        self.tmp.cleanup()

    def ok(self, cmd, cwd=None):
        return tools.classify(cmd, cwd or self.cwd, self.roots)[0]

    def test_reads_run_now(self):
        for c in ["git status", "git log --oneline -5", "git diff HEAD~1", "Get-ChildItem -Recurse",
                  "ls src", "Get-Content src/app.py | Select-Object -First 40", "ollama ps", "ollama list",
                  "Select-String -Path src -Pattern TODO", "python --version", "git branch -a", "git stash list",
                  "rg memory src", "cat README.md", "git log --pretty=format:%h-%s -3"]:
            self.assertTrue(self.ok(c), c)

    def test_changes_need_approval(self):
        for c in ["git commit -am x", "git push", "git branch new", "git tag v1", "git stash",
                  "Remove-Item src", "rm -rf src", "python script.py", "npm install", "ollama pull qwen3:8b",
                  "ollama rm vireax", "Set-Content a.txt hi", "echo hi > a.txt", "git status; rm x",
                  "git status && rm x", "ls | Remove-Item", "Get-Content $env:USERPROFILE/.ssh/id_rsa",
                  "Get-ChildItem | ForEach-Object { Remove-Item $_ }", "git -c core.pager=calc log",
                  "git diff --output=../x", "find . -delete", "Invoke-WebRequest https://x.y",
                  "curl https://x.y", "Start-Process notepad", "git log `rm x`", "cat (Remove-Item x)"]:
            self.assertFalse(self.ok(c), c)

    def test_paths_must_stay_inside(self):
        self.assertFalse(self.ok("Get-Content ../../secret.txt"))
        self.assertFalse(self.ok("Get-ChildItem C:\\\\Windows"))
        self.assertFalse(self.ok("cat /etc/passwd"))
        self.assertFalse(self.ok("ls ~"))
        self.assertFalse(self.ok("Get-ChildItem env:"))
        self.assertFalse(self.ok("Get-ChildItem HKLM:\\Software"))
        self.assertFalse(self.ok("Get-Content \\\\server\\share\\x"))
        self.assertTrue(self.ok("ls " + os.path.join(self.cwd, "src")))

    def test_cwd(self):
        self.assertEqual(tools.resolve_cwd(None, self.roots), self.roots[0])
        self.assertEqual(tools.resolve_cwd("proj", self.roots), self.roots[0])
        self.assertEqual(tools.resolve_cwd("src", self.roots), os.path.join(self.roots[0], "src"))
        self.assertIsNone(tools.resolve_cwd(self.root, self.roots))
        self.assertIsNone(tools.resolve_cwd("../..", self.roots))
        self.assertFalse(tools.classify("ls", None, self.roots)[0])

    def test_pending_is_single_use(self):
        p = tools.Pending()
        aid = p.add({"call": {"command": "x", "cwd": "."}})
        self.assertIsNotNone(p.take(aid))
        self.assertIsNone(p.take(aid))


if __name__ == "__main__":
    unittest.main()
