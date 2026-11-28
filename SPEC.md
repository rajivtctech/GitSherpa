# Sherpa for Git (GitSherpa) — Specifications Sheet

| | |
|---|---|
| **Document** | GITSHERPA-SPEC |
| **Revision** | 1.5 |
| **Date** | 28 Nov 2026 |
| **Author** | Rajiv Tyagi, T&C Technology |
| **Status** | Agreed 28 Nov 2026. Changes from here on are made by revising this sheet. |
| **Public name** | **Sherpa for Git**. Repository, package and binary: `gitsherpa` (see O-1) |
| **Licence** | GNU GPL v3.0 or later |
| **Repository** | `github.com/rajivtctech/GitSherpa` (public) |

---

## 1. Purpose

GitSherpa is a desktop graphical front-end for Git. It guides users at every level, from
someone who has never heard of version control ("explain it like I'm five") up to an expert
who wants fast access to advanced operations.

Existing GUIs such as Git Cola are laid out around Git's internals: index, working tree,
diff panes. GitSherpa is laid out around the **Git workflow**. The screen shows the steps a
person takes, in the order they take them, so a beginner can see what comes next without
being told.

## 2. Design principles

| # | Principle | Meaning |
|---|---|---|
| P-1 | **Workflow first** | The main navigation is the sequence of workflow steps, not a set of panes. |
| P-2 | **Explain before acting** | Every selectable element (button, menu item, list item, option, checkbox) has a help blurb that says what the user is about to do. |
| P-3 | **Verbosity follows skill** | Help is long and plain at low levels and short at high levels. The user chooses their level and can change it at any time. |
| P-4 | **Nothing hidden** | Every action shows the exact `git` command it will run. A command log records everything that ran. |
| P-5 | **Safe by default** | Destructive operations are guarded, and an automatic backup is taken first so they can be undone. |
| P-6 | **Real Git** | GitSherpa drives the installed `git` CLI. Repositories stay fully compatible with any other tool. |

## 3. Users and user levels

The user selects a level on first launch, and can change it from the toolbar at any time.
The level controls **help verbosity**, **confirmation prompts** and **which features are
visible**.

| Level | Name | Who | Help style | Confirmations | Features shown |
|---|---|---|---|---|---|
| L1 | **Basecamp** (ELI5) | Never used version control | Full blurb: plain-language analogy, what will happen, what will *not* happen, how to undo. No jargon without a definition. | Every action that changes anything | Core workflow only (§4 steps 1–6, simplified) |
| L2 | **Trekker** | Knows the basics, still learning | Two to three sentences plus the git command, with key terms linked to the glossary | Actions that change history or the remote | Core workflow plus branches, merge, stash, tags |
| L3 | **Climber** | Uses Git daily | One line plus the command | Destructive actions only | All of L2 plus rebase, cherry-pick, hunk/line staging, reflog, remotes management |
| L4 | **Summit** (Expert) | Expert | Tooltip and command preview only | Destructive actions only (can be turned off per action) | Everything, including interactive rebase, bisect, worktrees, submodules, raw command box |

*Level names follow the sherpa theme. Behaviour is fixed by this table, whatever the names
end up being.*

## 4. Workflow structure (the main screen)

A vertical **Workflow Rail** on the left lists the steps. Each step shows a status badge, for
example "3 files changed" or "2 commits not shared yet". The rail highlights the step the
user most likely needs next, based on the repository's state.

| Step | Label (L1 wording) | Git concepts | Main actions |
|---|---|---|---|
| 1 | **Get a project** | init, clone, open | Create new repository · Clone from URL · Open existing folder · Recent projects |
| 2 | **Choose where to work** | branches | See current branch · Create branch · Switch branch · (L2+) rename/delete branch |
| 3 | **Make changes** | working tree, status | Changed / new / deleted files list · Diff viewer · Open in editor · Discard changes (guarded) |
| 4 | **Pick what to save** | staging / index | Stage / unstage file · (L3+) stage hunk / line · Stage all |
| 5 | **Save a snapshot** | commit | Message editor with guidance (summary line, body) · Commit · (L2+) amend last commit |
| 6 | **Share & update** | remotes, fetch, pull, push | Fetch · Pull · Push · Set upstream · (L3+) manage remotes |
| 7 | **Combine work** | merge, rebase, conflicts | Merge branch · (L3+) rebase · Guided conflict resolver |
| 8 | **Look back & undo** | log, revert, reset, reflog | History graph · Inspect commit · Revert commit · Undo last GitSherpa action · (L3+) reset, reflog, cherry-pick |

Expert extras (L3/L4) are reached from step 8 and from an **Advanced** drawer: stash, tags,
interactive rebase, bisect, worktrees, submodules, `.gitignore` editor, config editor, raw
command box.

### 4.1 Screen layout

```
┌──────────────┬───────────────────────────────────────┬──────────────────────┐
│ WORKFLOW     │  STEP WORKSPACE                       │  HELP PANEL          │
│ RAIL         │  (file list / diff / graph / forms    │  (blurb for whatever │
│ 1 Get proj ✓ │   for the selected step)              │   is hovered or      │
│ 2 Branch  ✓  │                                       │   focused; level-    │
│▶3 Changes (3)│                                       │   appropriate)       │
│ 4 Pick       │                                       │                      │
│ 5 Snapshot   │                                       │  ── Command ──       │
│ 6 Share  ↑2  │                                       │  git add src/a.py    │
│ 7 Combine    │                                       │                      │
│ 8 Look back  │                                       │  [Glossary] [More…]  │
├──────────────┴───────────────────────────────────────┴──────────────────────┤
│ COMMAND LOG (collapsible): every git command run, its output and exit code    │
└───────────────────────────────────────────────────────────────────────────────┘
Toolbar: [Repo ▾] [Branch ▾] [Level: Basecamp ▾] [Undo last action] [Settings]
```

## 5. Help system

| ID | Requirement |
|---|---|
| H-1 | Every selectable UI element has a registered **help key**. Hovering over it or giving it keyboard focus shows its blurb in the Help Panel. Mouse is not required (accessibility). |
| H-2 | Each help key has text for every level at which its element is visible (UI keys for expert-only widgets declare `min_level`) (an element first shown at L3 needs L3 and L4 text). The text is held in data files (`help/<lang>/*.toml`, read with the standard-library `tomllib`, so there is no extra dependency), not in code. |
| H-3 | An L1 blurb follows a fixed template: **What this does** · **Think of it like…** (analogy) · **What will change** · **What won't change** · **How to undo**. |
| H-4 | Before any action that changes anything, a **confirmation card** (shown according to the level, see §3) repeats the blurb, shows the exact command and offers *Do it* / *Cancel* / *Don't ask again for this action* (L3+ only). |
| H-5 | A **glossary** (commit, branch, remote, HEAD, staging…) is linked from blurbs. Every term defined in plain language with a small diagram where useful. |
| H-6 | **Guided prompts** (a banner above every step, from a pure `guidance()` function). When the repository is in a notable state (merge conflict, detached HEAD, diverged from remote, nothing staged, no upstream), a banner explains the situation and lists the next steps at the current level. |
| H-7 | **Error translation.** Common git error messages are matched and explained in plain language, with a suggested fix. The raw output is always available. |
| H-8 | A unit test fails if any registered action or help key lacks text for any level at which it is visible, if any `[[term]]` glossary link fails to resolve, or if any selectable widget in the window has no help key. This enforces H-1 and H-2. |
| H-9 | Help text is translatable. English ships first. The file layout allows other languages, Hindi included, later. |

## 6. Functional requirements

### 6.1 Core (L1–L2)
| ID | Requirement |
|---|---|
| F-1 | Create a repository (`git init`), clone (HTTPS and SSH) with progress, open an existing folder. Keep a recent-projects list. |
| F-2 | Show working-tree status (parsed `git status --porcelain=v2 -z`), refreshed on window focus and through a filesystem watcher on the root, `.git`, first-level folders and the folders of changed files. Folder watches don't report in-place file edits, so the refresh on window activation is the main trigger. |
| F-3 | Side-by-side and inline diff viewer with diff colouring and syntax highlighting (keywords, strings, comments, numbers, tags and keys, by file extension; it switches language at each file header in multi-file diffs). Binary and large files are detected and summarised, not rendered. File headers are hidden below L3. |
| F-4 | Stage/unstage files. Commit with message guidance: a 50/72 character hint and an empty-message guard. |
| F-5 | Create, switch, rename and delete branches. Warn about uncommitted changes before switching, with an offer to stash them. |
| F-6 | Fetch, pull (merge or rebase, per config; merge when neither `pull.rebase` nor `pull.ff` is set, so git ≥ 2.33 never refuses a divergent pull), push, set upstream. Ahead/behind counts on the rail. Guided recovery: a rejected push offers "get updates, then share"; unrelated histories (a hosted repo created with a README) offer to combine them; a credential-helper hint appears for HTTPS remotes with no helper set. At L1, "Connect to an online copy" (`remote add origin`) is offered when there is no remote. Full remote management stays at L3 (F-23). |
| F-7 | History graph (branch lanes) with commit inspection: message, author, files, diff. |
| F-8 | Revert a commit. Merge a branch. |
| F-9 | Guided conflict resolver: per-file *keep mine / keep theirs / edit*, a three-pane view (yours from stage 2, theirs from stage 3, the editable result), mark resolved with a warning if markers remain, then continue or abort. Covers merges, conflicting pulls and reverts, and modify/delete conflicts (keeping a deletion runs `git rm`). The resolution tools are visible at L1 whenever a conflict exists, because conflicts reach L1 through "Get updates". Starting a merge stays at L2. Each resolution can be undone with `checkout -m`. |
| F-10 | Stash (save, list, apply, pop, drop) and tags (create, list, push, delete). |
| F-11 | First-run wizard: check git is installed and its version, set `user.name`/`user.email` if missing, choose a level, with an optional 2-minute guided tour on a sandbox repository. |

### 6.2 Advanced (L3–L4)
| ID | Requirement |
|---|---|
| F-20 | Hunk- and line-level staging and unstaging: select lines in the inline diff, or put the cursor in a hunk. GitSherpa builds a partial patch and applies it with `git apply --cached --recount` (add `--reverse` to unstage). New, untracked files are staged whole. |
| F-21 | Rebase onto a branch (L3). Conflicts open the step 7 resolver, which swaps its labels and the "keep mine" mapping, because during a rebase stage 3 is your replayed commit. Interactive rebase (L4) with a drag-and-drop todo list (pick/reword/squash/fixup/drop), written through `GIT_SEQUENCE_EDITOR`. Reword becomes `pick` + `exec git commit --amend -F <file>`. Ranges containing merges are refused. |
| F-22 | Cherry-pick (conflicts resolved in step 7). Reset soft/mixed/hard from History or Recent positions: hard is destructive and backed up, and every mode can be undone (mixed restores the index tree, hard re-applies the backup with `stash apply --index`). Reflog browser ("Recent positions") with "create a branch here" for recovery. |
| F-23 | Manage remotes (add, rename, remove, change URL). |
| F-24 | Bisect assistant (good/bad/skip with progress). |
| F-25 | Worktrees (list, add with an existing or new branch, remove, open in GitSherpa) and submodules (list, add, update --init --recursive). |
| F-26 | `.gitignore` editor with 13 starter templates, and a config editor for local/global values. Both at L3. Config changes can be undone. |
| F-27 | Raw command box (L4): runs any `git` command in the repository (shell-style quoting) and shows the output. It's a barrier for Undo; the reflog is the safety net. |

### 6.3 Safety
| ID | Requirement |
|---|---|
| S-1 | Destructive operations are discard, `reset --hard`, `clean`, `branch -D`, force push, amend after push, and stash drop. Each is marked with a red badge and always needs confirmation unless turned off per action at L4. |
| S-2 | Before any destructive operation, GitSherpa records a **safety ref** under `refs/gitsherpa/backup/<timestamp>`, and a stash-like snapshot of uncommitted work where relevant. Undoing it is one click. |
| S-3 | Force push uses `--force-with-lease`, never bare `--force`. |
| S-4 | **Undo last action** reverses the last GitSherpa operation where Git allows it: index operations by restoring the index tree recorded beforehand (`write-tree`/`read-tree`); commits with `reset --soft`; pulls, merges and reverts with `reset --keep`; discards from the safety ref. Undo refuses if HEAD or the branch has changed since the action. Actions that can't be undone (push, trash, init) record a barrier, so Undo explains them instead of reaching past them. Where an action can't be undone, the confirmation card says so in advance. |
| S-5 | Safety refs are pruned after a configurable period (default 30 days). They never reach the remote. |
| S-6 | GitSherpa never stores credentials. Authentication goes through git's credential helpers and the SSH agent. A clear prompt explains authentication failures. |

## 7. Non-functional requirements

| ID | Requirement |
|---|---|
| N-1 | **Stack:** Python ≥ 3.12 (raised from 3.11 in Rev 1.2: PySide6 6.12 on Python 3.11 aborts with a `bool_dealloc` reference-count error after the test run; 3.12 made `True`/`False` immortal), PySide6 (Qt 6). No GitPython/pygit2. Git is driven through `QProcess`/`subprocess` with machine-readable output (`--porcelain=v2`, `-z`, `--format=`). |
| N-2 | **Requires** git ≥ 2.30 on PATH. GitSherpa detects and reports the version. |
| N-3 | **Responsive:** git commands run off the UI thread. Long operations (clone, fetch, push) show progress and can be cancelled. |
| N-4 | **Performance target:** status refresh ≤ 300 ms on a repository with 10,000 tracked files on the dev laptop. History graph pages in 500-commit chunks. |
| N-5 | **Platforms:** Linux (primary; KDE Plasma 6 / Wayland tested), Windows 10/11 (tested in the Win11 VMware VM; Qt6 GUIs do not run under Wine), macOS (best effort, not tested in-house). |
| N-6 | **Packaging:** PyInstaller single-file builds for Linux and Windows through GitHub Actions on version tags, as for DigiPotLab. Also `pip install` from source. |
| N-7 | **Theming:** follows the system light/dark theme. Readable at 125–200 % scaling. |
| N-8 | **Accessibility:** full keyboard navigation, focus-driven help (H-1), no information conveyed by colour alone. |
| N-9 | **Quality:** unit tests for the git output parsers and the help-coverage test (H-8). Integration tests run against scratch repositories in a temp directory. CI on push. |
| N-10 | **Privacy:** no telemetry and no network access except what git itself does. |

## 8. Architecture (outline)

```
gitsherpa/
  app.py              entry point, QApplication, settings
  git/                GitRunner (async QProcess), parsers (status, log, diff, branch), errors→plain-language map
  actions/            ActionRegistry: one Action per operation (id, git argv builder, level, destructive?, help key, undo strategy)
  safety/             safety refs, undo stack
  ui/                 main window, workflow rail, step workspaces, help panel, confirmation card, command log, dialogs
  help/en/*.toml      help blurbs per key × level, glossary, error translations
tests/
docs/                 User Guide, screenshots
```

Every operation is an **Action** in a single registry. The UI, the help panel, the
confirmation card, the command log and the help-coverage test all read from that registry,
so a new feature can't ship without its help text.

The core actions (§6.1) are registered in M1. The advanced actions (§6.2) are registered in M5,
together with their help text.

## 9. Deliverables

| # | Deliverable |
|---|---|
| D-1 | This specifications sheet, kept current. |
| D-2 | Source code (GPLv3) in the public GitHub repository. |
| D-3 | Release binaries: Linux and Windows single-file builds. |
| D-4 | **User Guide** (verbose, beginner to expert): what Git and GitSherpa are, installation, first run, everyday workflow walkthrough, each step in depth, advanced features, troubleshooting, error reference, glossary, command reference. Markdown source, PDF (A4, plus A5 and B5 copies) and HTML builds, with screenshots. The reference chapters are generated from the code (`docs/tools/gen_reference.py`). |
| D-5 | README with screenshots, install instructions and contribution notes. |

*Costing sheets: none. This is an internal open-source project, not customer work.*

## 10. Milestones

| M | Scope | Exit criteria |
|---|---|---|
| M0 | Spec agreed, repository scaffold, CI, licence | This document at Rev 1.0 |
| M1 | GitRunner + parsers + ActionRegistry + help system + help-coverage test | Parsers tested against real repositories; empty UI shell shows help on hover/focus |
| M2 | Main window, workflow rail, steps 1–5 (open/clone/init, branch, changes, stage, commit) | A beginner can make a first commit with no outside help |
| M3 | Step 6 (remotes) + step 8 basics (history graph, revert) + safety refs + undo | Push/pull against a GitHub repository; destructive actions undoable |
| M4 | Step 7 (merge, conflict resolver), stash, tags, guided prompts, error translation | Conflict resolved end-to-end at L1 |
| M5 | L3/L4 features (§6.2) | All F-20…F-27 working |
| M6 | User Guide, packaging, Windows test, Release 0.1.0 | Binaries on GitHub Releases; guide PDF published |

## 11. Out of scope (v1)

- Hosting-service features: pull requests, issues, CI status (GitHub/GitLab APIs). Possible later as plug-ins.
- Built-in text editor beyond the conflict and commit-message editors. Files open in the user's editor.
- Git LFS management, beyond showing that a repository uses it.
- Mercurial, SVN or other version control systems.

## 12. Open items

| # | Item | Status |
|---|---|---|
| O-1 | **Name vs. Git trademark.** The Git Trademark Policy (git-scm.com/about/trademark) requires written permission from Software Freedom Conservancy to use "Git" inside a new word ("GitSherpa") for a public product. Using "*Sherpa* for Git" is allowed without permission. Options: (a) email trademark@sfconservancy.org asking for permission for "GitSherpa"; (b) publish as **"Sherpa for Git"** with the repository and binary named `gitsherpa`; (c) choose another name. | **Resolved 28 Nov 2026: option (c).** Publish now as "Sherpa for Git" (`gitsherpa`). Request permission for "GitSherpa" from SFC, and rename if it is granted. |
| O-2 | User-level names (Basecamp / Trekker / Climber / Summit). | Agreed: keep |
| O-3 | Hindi help text. | Agreed: after v1 |
| O-4 | Send the trademark permission request to trademark@sfconservancy.org. | **Sent 28 Nov 2026** by Rajiv. Awaiting SFC's reply. If "GitSherpa" is granted, rename the product (display name, help text, guide, release names); if refused, stay "Sherpa for Git". |
| O-5 | GUI credential prompt (GIT_ASKPASS / SSH_ASKPASS) for HTTPS remotes with no credential helper, and for SSH passphrases. Credentials go straight to git and are never stored (S-6). A user's own GIT_ASKPASS is respected. | **Done in M5.** Tested on Linux with `git credential fill`, and on Windows 11 (Git for Windows 2.56.1, windowed PyInstaller build) by `--self-test` in the VM and on the CI runner, 28 Nov 2026. |

## 13. Revision history

| Rev | Date | Change |
|---|---|---|
| 0.1 | 28 Nov 2026 | First draft |
| 1.0 | 28 Nov 2026 | Agreed. O-1 resolved as (c). Help files in TOML. Help required only at levels where an element is visible. Remotes management moved to L3 in §4 to match §3 and F-23. |
| 1.5 | 28 Nov 2026 | M6 delivered; Release 0.1.0. Windows 11 VM test passed (self-test, welcome window, tour). F-11 completed: a first-run welcome window (Git check, level, identity), a practice project and a 10-page guided tour, all reachable again from a new Help menu. `--self-test` and `--version` options. PyInstaller builds for Linux and Windows through `release.yml`, self-tested on the runners. User Guide (D-4) in Markdown, HTML and PDF in A4, plus A5 and B5 copies; its reference chapters are generated from the registry and help files, and a test fails if they drift. The UI and help text now call the program "Sherpa for Git" or "Sherpa", never "GitSherpa" (O-1). |
| 1.4 | 28 Nov 2026 | M5 delivered: F-20 to F-27 (line staging, rebase and interactive rebase, cherry-pick, reset, reflog, remotes, bisect, worktrees, submodules, .gitignore and config editors, command box), F-3 syntax highlighting (a regex highlighter for about 20 languages, keeping the diff backgrounds), and O-5 GUI askpass. Advanced drawer became tabbed. Undo covers the new actions. |
| 1.3 | 28 Nov 2026 | M4 delivered: step 7 (merge, guided resolver), the Advanced drawer (stash, tags), guided prompts (operation in progress, detached HEAD, diverged from upstream, external rebase). Conflict tools moved to L1 (F-9). Undo now covers resolutions, finishing a merge or revert, stash save/drop and tag create/delete. Stash drop pins the entry under a safety ref. 4 more error explanations. |
| 1.2 | 28 Nov 2026 | M3 delivered: step 6 live, history graph with inspect and revert, Undo last action, backup pruning (S-5). Brought forward: a conflict banner for half-finished merges and reverts, with cancel (part of H-6). Added actions: connect to an online copy (L1), combine unrelated histories, cancel a revert. F-6 and S-4 detailed. O-5 added. Minimum Python raised to 3.12 (N-1). |
| 1.1 | 28 Nov 2026 | M2 delivered. Brought forward from later milestones: the identity part of F-11, the error-translation framework (H-7, 14 entries), and safety backups for discard (S-2; undo stays in M3). F-3 language syntax highlighting deferred to M5. Added actions: move an untracked file to the system trash, refresh, set identity. |
