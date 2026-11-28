# Sherpa for Git (`gitsherpa`)

A guided, workflow-first desktop GUI for Git, for everyone from complete beginners
("explain it like I'm five") to experts.

- **Workflow rail.** Eight steps in the order you actually work: get a project → choose a
  branch → make changes → pick what to save → save a snapshot → share → combine → look back.
- **Four levels.** *Basecamp* (ELI5), *Trekker*, *Climber* and *Summit* (expert). Help text,
  confirmations and visible features adapt to the level you pick.
- **Help for everything.** Point at or tab to any control and the Help Panel explains what
  it does before you click, with the exact `git` command it will run. A test fails the build
  if any control lacks help text.
- **Safe by default.** Destructive actions are flagged, need confirmation, and take an
  automatic backup first. Force push is always `--force-with-lease`.
- **Real Git underneath.** It drives your installed `git`, so it works alongside the command
  line and any other tool.

**Status:** M5. All eight steps work for beginners, and the Climber/Summit tools are in:
line-by-line staging, rebase and interactive rebase, cherry-pick, reset, the reflog
("Recent positions"), remotes, bisect, worktrees, submodules, `.gitignore` and config editors,
and a raw command box. Diffs are syntax-highlighted, and a sign-in window appears when Git needs
credentials. Next: the User Guide and release builds (M6). See [SPEC.md](SPEC.md) for the full specification and
milestones.

## Run from source

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[test]"
.venv/bin/gitsherpa          # or: .venv/bin/python -m gitsherpa
.venv/bin/python -m pytest   # tests (headless; set QT_QPA_PLATFORM=offscreen if needed)
```

Requires Python 3.12+ and Git 2.30+.

## Help text

All help lives in `gitsherpa/help/en/*.toml`: one table per action or UI element, with text
for each level. Glossary links are written `[[term]]`. Corrections and translations are
welcome.

## Name

"Git" is a trademark of Software Freedom Conservancy. This project is published as
**Sherpa for Git**, which is the naming form the
[Git trademark policy](https://git-scm.com/about/trademark) allows. It is not affiliated
with or endorsed by the Git project.

## Licence

GNU General Public License v3.0 or later. See [LICENSE](LICENSE).
