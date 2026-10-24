"""Commands VIREÁX may run on this computer, and the rule for which ones need the user's tap.

VIREÁX gets one tool, run_command. A command runs straight away only when all of this holds:
  * it starts with a command on the read-only list below (git and ollama: read subcommands only),
  * it has no shell syntax that could hide a second action (; & > < ` $ { } ( ) or a newline),
  * every pipe goes into a formatting/filtering command (Select-Object, Sort-Object, …),
  * every path it names, and the folder it runs in, is inside the project folders.
Anything else becomes a pending action: the app shows the exact command and folder, and it runs
only if the user taps Run. Denied or expired actions never run.
"""
import os
import re
import secrets
import shlex
import subprocess
import threading
import time
from pathlib import Path

IS_WINDOWS = os.name == "nt"
SHELL_NAME = "PowerShell" if IS_WINDOWS else "bash"
RUN_TIMEOUT_S = 120
OUTPUT_CAP = 12_000       # characters of output returned to the model
PENDING_TTL_S = 30 * 60
MAX_STEPS = 8             # model turns per message

DEFAULT_ROOT_NAMES = ["CivilisationOne", "MirrorME-VIREAX", "VIREAX", "Router", "CVone"]

READ_COMMANDS = {
    "get-childitem", "gci", "ls", "dir", "get-content", "gc", "cat", "type", "select-string", "sls",
    "get-item", "gi", "test-path", "resolve-path", "get-location", "pwd", "measure-object", "measure",
    "get-filehash", "get-process", "get-date", "whoami", "hostname", "get-command", "where.exe", "which",
    "findstr", "tree", "rg", "head", "tail", "wc", "grep", "nvidia-smi", "get-psdrive",
}
PIPE_COMMANDS = {
    "select-object", "select", "sort-object", "sort", "select-string", "sls", "measure-object", "measure",
    "format-table", "ft", "format-list", "fl", "out-string", "head", "tail", "wc", "grep", "findstr", "uniq",
}
GIT_READ = {"status", "log", "diff", "show", "rev-parse", "ls-files", "blame", "describe", "shortlog", "grep"}
GIT_LIST_ONLY = {   # read-only only with these flags; with a name they create or change things
    "branch": {"-a", "-r", "-v", "-vv", "--list", "--all", "--remotes", "--show-current"},
    "remote": {"-v", "--verbose"},
    "tag": {"-l", "--list"},
    "stash": set(),   # only "git stash list"
}
GIT_BAD_FLAGS = ("-c", "--output", "--ext-diff", "--exec", "--upload-pack", "-o", "--config-env")
OLLAMA_READ = {"list", "ls", "ps", "show"}
VERSION_ONLY = {"python", "python3", "py", "node", "npm", "ollama", "git", "pip", "uv"}
FORBIDDEN_CHARS = re.compile(r"[;&><`${}()\n\r]")

TOOL_SPEC = {
    "type": "function",
    "function": {
        "name": "run_command",
        "description": (f"Run a {SHELL_NAME} command on the user's computer and get its output. "
                        "Reading (listing, searching, viewing files, git status/log/diff, ollama list/ps) "
                        "inside the project folders runs immediately. Anything that changes something "
                        "waits for the user to approve it in the app."),
        "parameters": {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": f"One {SHELL_NAME} command."},
                "cwd": {"type": "string", "description": "Folder to run in: one of the project folders "
                                                         "or a folder inside one. Defaults to the first."},
                "reason": {"type": "string", "description": "One short sentence on why, shown to the user."},
            },
            "required": ["command"],
        },
    },
}


def default_roots():
    home = Path.home()
    return [str(home / n) for n in DEFAULT_ROOT_NAMES if (home / n).is_dir()]


def clean_roots(roots):
    out = []
    for r in roots or []:
        p = str(r or "").strip()
        if not p:
            continue
        p = str(Path(os.path.expanduser(p)).resolve())
        if p not in out:
            out.append(p)
    return out


def _inside(path, roots):
    try:
        p = Path(path).resolve()
    except (OSError, RuntimeError, ValueError):
        return False
    for r in roots:
        rp = Path(r)
        if p == rp or rp in p.parents:
            return True
    return False


def resolve_cwd(cwd, roots):
    """The folder a command runs in, or None when it's outside the project folders."""
    if not roots:
        return None
    if not cwd:
        return roots[0]
    p = Path(os.path.expanduser(str(cwd)))
    if not p.is_absolute():
        # a bare name like "VIREAX" means that project folder
        match = next((r for r in roots if Path(r).name.lower() == str(cwd).strip("\\/").lower()), None)
        p = Path(match) if match else Path(roots[0]) / p
    p = p.resolve()
    return str(p) if _inside(p, roots) and p.is_dir() else None


def _tokens(segment):
    try:
        toks = shlex.split(segment, posix=False)
    except ValueError:
        return None
    return [t[1:-1] if len(t) >= 2 and t[0] == t[-1] and t[0] in "'\"" else t for t in toks]


def _path_like(tok):
    return ("/" in tok or "\\" in tok or ":" in tok or tok.startswith("~") or tok.startswith(".."))


def _paths_ok(tokens, cwd, roots):
    for t in tokens:
        if t.lower().startswith(("--format=", "--pretty=", "--date=")):
            continue   # git output formats, not paths
        val = t.split("=", 1)[1] if t.startswith("-") and "=" in t else (None if t.startswith("-") else t)
        if val is None or not _path_like(val):
            continue
        if "://" in val:
            return False
        if ":" in val:
            # only a full drive path (C:\x) can be checked; env:, HKLM:, C:x and the like can't
            if not re.match(r"^[A-Za-z]:[\\/]", val) or not IS_WINDOWS:
                return False
        if val.startswith("\\\\"):
            return False   # network share
        p = Path(os.path.expanduser(val))
        if not p.is_absolute():
            p = Path(cwd) / p
        if not _inside(p, roots):
            return False
    return True


def _first_ok(tokens):
    name = tokens[0].lower()
    base = name[:-4] if name.endswith(".exe") else name
    args = [t.lower() for t in tokens[1:]]
    if base == "git":
        if any(a == f or a.startswith(f + "=") for a in args for f in GIT_BAD_FLAGS):
            return False
        sub = next((a for a in args if not a.startswith("-")), None)
        if sub is None:
            return args in (["--version"], ["-v"])
        rest = args[args.index(sub) + 1:]
        if sub in GIT_READ:
            return True
        if sub == "stash":
            return rest == ["list"]
        if sub in GIT_LIST_ONLY:
            return all(a in GIT_LIST_ONLY[sub] for a in rest)
        return False
    if base == "ollama":
        sub = args[0] if args else ""
        return sub in OLLAMA_READ or args == ["--version"]
    if base in VERSION_ONLY:
        return args in (["--version"], ["-v"], ["-V"])
    if base == "find":
        return False   # -delete / -exec
    return base in READ_COMMANDS


def classify(command, cwd, roots):
    """(runs_now, why). runs_now is True only for read-only commands inside the project folders."""
    cmd = str(command or "").strip()
    if not cmd:
        return False, "empty command"
    if cwd is None:
        return False, "the folder is outside the project folders"
    if FORBIDDEN_CHARS.search(cmd):
        return False, "uses redirects, chaining or variables, which can change things"
    segments = [s.strip() for s in cmd.split("|")]
    if any(not s for s in segments):
        return False, "malformed pipe"
    for i, seg in enumerate(segments):
        toks = _tokens(seg)
        if not toks:
            return False, "couldn't parse the command"
        if i == 0 and not _first_ok(toks):
            return False, "isn't on the read-only list"
        if i > 0 and toks[0].lower() not in PIPE_COMMANDS:
            return False, "pipes into a command that isn't read-only"
        if not _paths_ok(toks[1:], cwd, roots):
            return False, "names a path outside the project folders"
    return True, "read-only, inside the project folders"


def run(command, cwd):
    """Run one command. Returns {exit, output, seconds}."""
    if IS_WINDOWS:
        prefix = ("[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; "
                  "$ProgressPreference='SilentlyContinue'; ")
        argv = ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                "-Command", prefix + command]
    else:
        argv = ["bash", "-c", command]
    t0 = time.time()
    try:
        p = subprocess.run(argv, cwd=cwd, capture_output=True, timeout=RUN_TIMEOUT_S,
                           stdin=subprocess.DEVNULL)
        out = (p.stdout or b"").decode("utf-8", "replace") + (p.stderr or b"").decode("utf-8", "replace")
        code = p.returncode
    except subprocess.TimeoutExpired as e:
        out = ((e.stdout or b"") + (e.stderr or b"")).decode("utf-8", "replace") + \
              f"\n[stopped after {RUN_TIMEOUT_S}s]"
        code = -1
    except OSError as e:
        out, code = f"couldn't start the command: {e}", -1
    out = out.strip()
    if len(out) > OUTPUT_CAP:
        half = OUTPUT_CAP // 2
        out = out[:half] + f"\n[… {len(out) - OUTPUT_CAP} characters cut …]\n" + out[-half:]
    return {"exit": code, "output": out or "(no output)", "seconds": round(time.time() - t0, 1)}


def tool_message(command, result):
    return f"exit code {result['exit']}\n{result['output']}"


def system_text(roots):
    folders = "\n".join("- " + r for r in roots) or "- (none set)"
    return ("You can run commands on the user's computer with the run_command tool "
            f"({SHELL_NAME}). Project folders:\n{folders}\n"
            "Read-only commands inside these folders run immediately. Any other command is shown to the "
            "user, who decides whether it runs; if they decline, accept it and don't try to work around it. "
            "Use the tool when the user asks about their files, repositories or this computer instead of "
            "guessing. Run one command per call. Only report output you actually received, and never "
            "claim a command ran or changed something unless its result says so.")


class Pending:
    """Actions waiting for the user's decision. Kept in memory; a restart drops them."""

    def __init__(self):
        self.lock = threading.Lock()
        self.items = {}

    def add(self, state):
        aid = "a_" + secrets.token_hex(6)
        with self.lock:
            now = time.time()
            self.items = {k: v for k, v in self.items.items() if now - v["at"] < PENDING_TTL_S}
            self.items[aid] = dict(state, at=now)
        return aid

    def take(self, aid):
        with self.lock:
            st = self.items.pop(aid, None)
        if st and time.time() - st["at"] > PENDING_TTL_S:
            return None
        return st
