# Running NovelForge — Step-by-Step Guide (Windows 11 & Linux)

NovelForge is the automated novel production system in this repo (`publishit`).
This guide takes you from a clean machine to a generated, exported novel on both
**Windows 11** and **Linux**.

> **Good to know:** NovelForge runs with or without a Claude API key. Without a
> key it uses a built-in deterministic *mock* backend so the whole pipeline (and
> the test suite) works offline. With a key, chapters are written by
> `claude-opus-4-8`. The commands below are identical either way — only the
> optional key-setup step differs per OS.

---

## What you'll do

1. Install Python 3.10+
2. Get the code
3. Create and activate a virtual environment
4. Install NovelForge
5. *(Optional)* Set your Claude API key
6. Generate a novel and export it
7. *(Optional)* Run the tests

---

## 1. Install Python 3.10+

Check whether Python is already installed.

**Windows 11 (PowerShell):**
```powershell
python --version
```
If it's missing or older than 3.10, install it:
- Easiest: `winget install Python.Python.3.12`
- Or download from <https://www.python.org/downloads/windows/> and **tick
  "Add python.exe to PATH"** in the installer.

Close and reopen PowerShell after installing, then re-check `python --version`.

**Linux (bash):**
```bash
python3 --version
```
If missing or too old:
```bash
# Debian / Ubuntu
sudo apt update && sudo apt install -y python3 python3-venv python3-pip git

# Fedora
sudo dnf install -y python3 python3-pip git

# Arch
sudo pacman -S --needed python python-pip git
```

---

## 2. Get the code

If you don't already have the repo locally:

**Windows 11 (PowerShell):**
```powershell
git clone https://github.com/icommishceo-prog/publishit.git
cd publishit
```

**Linux (bash):**
```bash
git clone https://github.com/icommishceo-prog/publishit.git
cd publishit
```

To run the version from this pull request specifically:
```bash
git fetch origin claude/automated-novel-production-n69dxc
git checkout claude/automated-novel-production-n69dxc
```

---

## 3. Create and activate a virtual environment

A virtual environment keeps NovelForge's dependencies isolated from system Python.

**Windows 11 (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
> If PowerShell blocks the activation script with an execution-policy error, run
> this once, then retry the activate command:
> ```powershell
> Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
> ```
> Using **Command Prompt (cmd.exe)** instead of PowerShell? Activate with:
> ```cmd
> .\.venv\Scripts\activate.bat
> ```

**Linux (bash):**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

Once activated, your prompt shows `(.venv)`. From here on, use `python` on both
platforms (inside the venv it points to the right interpreter).

---

## 4. Install NovelForge

```bash
python -m pip install --upgrade pip
python -m pip install -e .
```

This installs the package and its dependency (`anthropic`) and registers the
`novelforge` command. Verify:

```bash
novelforge genres
```

You should see a list of built-in genres and themes. (If `novelforge` isn't
found, you can always use `python -m novelforge.cli` in place of `novelforge`.)

---

## 5. (Optional) Set your Claude API key

Skip this to run on the offline mock backend. To generate real prose, set
`ANTHROPIC_API_KEY` **in the same terminal session** you'll run commands from.

**Windows 11 — PowerShell (current session only):**
```powershell
$env:ANTHROPIC_API_KEY = "sk-ant-..."
```
To persist it across sessions (then reopen the terminal):
```powershell
setx ANTHROPIC_API_KEY "sk-ant-..."
```

**Windows 11 — Command Prompt (cmd.exe):**
```cmd
set ANTHROPIC_API_KEY=sk-ant-...
```

**Linux (bash):**
```bash
export ANTHROPIC_API_KEY="sk-ant-..."
```
To persist it, add that line to `~/.bashrc` (or `~/.zshrc`) and reopen the shell.

Optional overrides (both OSes, same variable names):
`NOVELFORGE_MODEL` (default `claude-opus-4-8`), `NOVELFORGE_EFFORT` (default
`high`). Set `NOVELFORGE_USE_MOCK=1` to force the offline backend even with a key.

---

## 6. Generate a novel and export it

The commands are identical on Windows 11 and Linux.

```bash
# Start a new project (creates ./projects/<slug>.novel.json)
novelforge new --genre mystery --chapters 8 --seed 7

# Note the project path it prints, e.g.:
#   saved to: projects/the-long-way-home.novel.json
```

Then write, inspect, and export. Substitute your actual project path:

**Windows 11 (PowerShell):**
```powershell
novelforge write    projects\the-long-way-home.novel.json --all
novelforge show     projects\the-long-way-home.novel.json --chapter 1
novelforge analyze  projects\the-long-way-home.novel.json --chapter 1
novelforge approve  projects\the-long-way-home.novel.json --chapter 1
novelforge export   projects\the-long-way-home.novel.json -o book.md
```

**Linux (bash):**
```bash
novelforge write    projects/the-long-way-home.novel.json --all
novelforge show     projects/the-long-way-home.novel.json --chapter 1
novelforge analyze  projects/the-long-way-home.novel.json --chapter 1
novelforge approve  projects/the-long-way-home.novel.json --chapter 1
novelforge export   projects/the-long-way-home.novel.json -o book.md
```

What each command does:
| Command | Purpose |
|---|---|
| `new` | Generate concept + story bible + chapter outlines |
| `write --chapter N` / `--all` | Draft and run the 6-stage revision on chapter(s) |
| `show --chapter N` | Print a chapter, its human-likeness score, and revision notes |
| `analyze --chapter N` | Show the AI-pattern report and metrics for a chapter |
| `approve --chapter N` | Mark a chapter approved (author action) |
| `export -o book.md` | Write the manuscript to Markdown (add `--approved-only` to limit) |

### Library usage (optional)

The same flow from Python, on either OS:
```python
from novelforge import NovelProject

project = NovelProject.create(genre="mystery", num_chapters=8, seed=7)
chapter = project.produce_chapter(1)          # write + revise + humanize
print(chapter.human_score)

review = project.review()
review.approve(1)                              # ...or review.edit_chapter(1, new_text)
print(project.manuscript())
```

---

## 7. (Optional) Run the tests

```bash
python -m pip install pytest
pytest -q
```

All tests run offline on the mock backend — no API key required.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `python` not found (Windows) | Reinstall Python with **"Add to PATH"** ticked, or use the `py` launcher: `py -3 -m venv .venv`. |
| `novelforge: command not found` | Ensure the venv is activated, or run `python -m novelforge.cli ...`. |
| PowerShell won't run `Activate.ps1` | `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`, then retry. |
| `ModuleNotFoundError: anthropic` | You're outside the venv or skipped `pip install -e .`. Re-activate and reinstall. |
| Backend shows "mock (offline)" but you set a key | Set the key in the **same** terminal session (PowerShell `$env:` / cmd `set` / bash `export`), then re-run. `setx` only affects **new** terminals. |
| Want to confirm which backend is active | `novelforge new ...` prints `backend: <model>` or `backend: mock (offline)`. |

---

## Notes

- Generated projects live under `projects/` and are git-ignored, so they won't
  clutter your commits.
- A project file is self-contained: stop any time and resume later with
  `novelforge write <project> ...` — the full story memory is persisted.
- On the offline mock backend, the prose is a rough placeholder meant only to
  exercise the pipeline; human-quality prose comes from the real model.
