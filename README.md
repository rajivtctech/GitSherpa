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

![Sherpa for Git: the conflict resolver at Basecamp level](docs/user-guide/images/conflict.png)

## Download

Standalone builds for **Windows 10/11** and **Linux x86-64** are on the
[Releases page](https://github.com/rajivtctech/GitSherpa/releases), with the User Guide as PDF
(A4, A5 and B5). Git 2.30 or newer must be installed. Windows: unzip and run `gitsherpa.exe`.
Linux: unpack and run `./install.sh`. Check any build with `gitsherpa --self-test`.

## User Guide

The [User Guide](docs/user-guide/USER_GUIDE.md) starts from zero (what Git is, installing,
the first-run tour) and goes up to rebase, bisect and the full command reference. It covers
*Connecting to GitHub* and has a troubleshooting chapter. On first start, a welcome window
offers a 2-minute guided tour on a practice project.

| Basecamp help | Summit help |
|---|---|
| ![](docs/user-guide/images/help-level1.png) | ![](docs/user-guide/images/help-level4.png) |

**Status:** 0.1.0, the first release. All milestones M0–M6 in [SPEC.md](SPEC.md) are done.

## Run from source

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[test]"
.venv/bin/gitsherpa          # or: .venv/bin/python -m gitsherpa
.venv/bin/python -m pytest   # tests (headless; set QT_QPA_PLATFORM=offscreen if needed)
```

Requires Python 3.12+ and Git 2.30+.

## Building

- Binaries: `pyinstaller --clean --noconfirm packaging/gitsherpa.spec`. GitHub Actions
  (`.github/workflows/release.yml`) builds both platforms on every push, self-tests them, and
  publishes a release for each `v*` tag.
- User Guide: `docs/tools/gen_reference.py` regenerates the reference chapters from the code,
  `docs/tools/make_screenshots.py WORKDIR` re-renders the screenshots, and
  `docs/user-guide/build_guide.sh` builds the HTML and PDFs (needs pandoc and WeasyPrint).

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
