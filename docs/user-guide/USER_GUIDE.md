---
title: "Sherpa for Git — User Guide"
subtitle: "From your first snapshot to interactive rebase"
---

# Sherpa for Git — User Guide

*For Sherpa for Git 0.1. This guide starts from zero: no knowledge of Git or version control is assumed. Read Part I from the beginning if Git is new to you. If you already use Git, skim Part I, then go to the part you need: everyday work in Part II, power tools in Part III, reference tables in Part IV.*

**Contents**

- Part I — Getting started
  1. What Git is, and what Sherpa for Git does
  2. Installing
  3. First start: the welcome window and the tour
  4. The main window
  5. The four levels
  6. How Sherpa for Git keeps you safe
- Part II — The everyday workflow
  7. Step 1: Get a project
  8. Step 2: Choose where to work (branches)
  9. Step 3: Make changes
  10. Step 4: Pick what to save
  11. Step 5: Save a snapshot
  12. Step 6: Share & update, including **Connecting to GitHub**
  13. Step 7: Combine work, and resolving conflicts
  14. Step 8: Look back & undo
- Part III — Advanced tools (Trekker, Climber and Summit)
  15. Stash and labels
  16. Line-by-line staging
  17. Rebase, cherry-pick and moving a branch
  18. Interactive rebase: rewriting history
  19. Recent positions: the reflog
  20. Managing remotes
  21. Bisect: finding the snapshot that broke something
  22. Worktrees and submodules
  23. .gitignore and settings
  24. The command box
- Part IV — Reference
  25. Troubleshooting, including **Dubious ownership**
  26. Error messages explained
  27. Every button: command reference
  28. Every button, explained
  29. Glossary
  30. Files, settings, privacy and uninstalling

---

# Part I — Getting started

## 1. What Git is, and what Sherpa for Git does

### 1.1 The problem Git solves

Anyone who has saved `report-final.docx`, then `report-final-2.docx`, then `report-really-final.docx` has done version control by hand. It works until you need to know *what* changed between two of those copies, or which copy has the paragraph you deleted last Tuesday, or how to combine your copy with the one a colleague edited at the same time.

**Git** does this properly. It keeps the complete history of a folder of files: every saved state, who saved it, when, and a note saying why. You can look at any earlier state, compare two states line by line, undo a change made weeks ago without losing what came after, and work on two ideas at once without the ideas getting in each other's way. Git is used for program code, but it works for any text: websites, documentation, configuration files, notes, LaTeX papers, KiCad designs, recipes.

### 1.2 Six words you need

You will meet these words everywhere. Each is in the Glossary (Chapter 29) too.

| Word | Plain meaning |
|---|---|
| **Repository** ("repo", "project") | A folder whose history Git looks after. Git keeps that history in a hidden `.git` folder inside it. |
| **Commit** ("snapshot") | A saved state of the whole project, with a short message, your name and the time. Sherpa for Git says *snapshot* at Basecamp level and *commit* at higher levels. They are the same thing. |
| **Staging** ("picking") | Choosing which of your changes go into the next snapshot. You don't have to save everything at once. |
| **Branch** | A separate line of work. You can try an idea on a branch while the main version (usually called `main`) stays untouched. |
| **Remote** ("online copy") | Another copy of the repository, usually on a website such as GitHub, GitLab or Codeberg, or on a server at work. You *push* (share) your snapshots to it and *pull* (get) other people's from it. |
| **Merge** ("combine") | Bringing the changes from one branch into another. |

### 1.3 What Sherpa for Git adds

Git itself is a command-line program, and its commands are famously hard to learn. Sherpa for Git is a window on top of it, built around three ideas:

1. **The workflow is the menu.** The left side of the window is a list of the steps people actually take, in order: get a project, choose a branch, make changes, pick them, save a snapshot, share. A ▶ arrow marks the step you most likely need next.
2. **Everything explains itself.** Point at any button, list or box, or move to it with the Tab key, and the help panel on the right says what it will do before you click. How much it says depends on the **level** you choose, from Basecamp (everything explained in plain words) to Summit (just the command).
3. **Nothing is hidden, and almost everything can be undone.** Every action shows the exact Git command it will run, and the command log at the bottom records every command and Git's reply. Before anything risky, Sherpa for Git saves a hidden backup, and **Undo last action** in the toolbar reverses the last thing it did wherever Git allows.

Sherpa for Git runs the real `git` program installed on your computer. Your repositories stay ordinary Git repositories. You can use Sherpa for Git, the command line, your editor's Git support and any other Git tool on the same project, in any mix, at any time.

> **About the name.** Sherpa for Git is an independent project. Git and the Git logo are trademarks of Software Freedom Conservancy, and Sherpa for Git is not affiliated with or endorsed by the Git project or Software Freedom Conservancy. In the program and in this guide, "Sherpa" on its own means Sherpa for Git.

## 2. Installing

Sherpa for Git needs **Git 2.30 or newer**. It is a separate download on Windows and is usually already installed on Linux.

### 2.1 Install Git first

- **Windows:** download *Git for Windows* from <https://git-scm.com/download/win> and run the installer. The default answers are fine. Make sure *Git Credential Manager* stays selected: it is what signs you in to GitHub (see Connecting to GitHub, §12.2).
- **Linux (Debian, Ubuntu, Mint):** `sudo apt install git`
- **Linux (Fedora):** `sudo dnf install git`
- **Linux (Arch):** `sudo pacman -S git`
- **macOS:** run `git --version` in Terminal. If Git is missing, macOS offers to install the command-line tools.

Check it worked by opening a terminal (on Windows, *Git Bash* or *Command Prompt*) and typing `git --version`. You should see something like `git version 2.47.1`.

### 2.2 Install Sherpa for Git

Download the file for your system from the project's **Releases** page, <https://github.com/rajivtctech/GitSherpa/releases>.

| File | For |
|---|---|
| `SherpaForGit-windows-x64.zip` | Windows 10 and 11, 64-bit |
| `SherpaForGit-linux-x86_64.tar.gz` | Linux on 64-bit PCs (glibc 2.35 or newer: Ubuntu 22.04, Debian 12, Fedora 36 and later) |

**Windows.** Unzip the file, for example into `C:\Users\<you>\Programs\SherpaForGit`, and double-click `gitsherpa.exe`. The program isn't code-signed yet, so on first start Windows SmartScreen may say *"Windows protected your PC"*. Click **More info**, then **Run anyway**. To get a Start-menu entry, right-click `gitsherpa.exe` and choose **Pin to Start**.

**Linux.** Unpack the archive and run the installer script from the folder it makes:

```sh
tar xzf SherpaForGit-linux-x86_64.tar.gz
cd SherpaForGit-linux-x86_64
./install.sh
```

`install.sh` copies the program to `~/.local/bin/gitsherpa` and adds a menu entry with an icon for your user only (no administrator rights needed). You can also skip the installer and run `./gitsherpa` straight from the folder.

**From source (any system with Python 3.12 or newer):**

```sh
git clone https://github.com/rajivtctech/GitSherpa.git
cd GitSherpa
python3 -m venv .venv
.venv/bin/pip install .          # on Windows: .venv\Scripts\pip install .
.venv/bin/gitsherpa              # on Windows: .venv\Scripts\gitsherpa
```

### 2.3 Check the installation

`gitsherpa --self-test` checks that everything works without touching any of your files: it finds Git, loads the help, builds a practice project in a temporary folder, checks the sign-in helper and opens the main window. It prints a report ending in `RESULT: PASS`. On Windows, where the program has no console, give it a file name for the report: `gitsherpa.exe --self-test report.txt`. `gitsherpa --version` prints the version number.

### 2.4 Opening a project from the command line

`gitsherpa /path/to/project` starts Sherpa for Git with that project open.

## 3. First start: the welcome window and the tour

![The welcome window on first start](images/welcome.png)

The first time you start Sherpa for Git, the welcome window appears. It does four things:

1. **Checks Git.** You should see *✓ Git 2.xx found*. If it says Git was not found, install Git (§2.1) and start Sherpa for Git again. If your Git is older than 2.30, it still runs, but some features may fail. Update Git when you can.
2. **Asks how much help you want.** Pick one of the four levels. Click each one to read what it means. **If Git is new to you, choose Basecamp.** You can change the level at any time from the toolbar, and changing it never alters your project, only how much Sherpa explains and which tools it shows. Chapter 5 describes the levels in detail.
3. **Asks for your name and email,** if Git doesn't know them yet. Every snapshot records who made it. If you will share work on GitHub, use the email address of your GitHub account, so GitHub links your snapshots to you. You can leave this empty: Sherpa will ask again before your first snapshot. The name and email are stored in Git's own settings (`~/.gitconfig`), so command-line Git and other tools use them too.
4. **Offers the 2-minute tour,** on a practice project.

Press **Start** to continue, or **Skip** to go straight to the main window. The welcome window appears only once. Open it again any time from **Help ▸ Welcome and level…**.

### 3.1 The practice project and the guided tour

![The guided tour card](images/tour-intro.png)

If you leave *Open a practice project and take the 2-minute tour* ticked, Sherpa for Git makes a small practice project and opens it. It contains:

- one snapshot already saved, *"Start the practice project"*;
- `notes.txt`, a shopping list with one line added since that snapshot;
- `ideas.txt`, a new file Git hasn't seen before.

A small **tour card** then walks you through the eight steps. Each page selects a step on the rail and tells you what to look at and what to try there: see what changed in `notes.txt`, pick it for the next snapshot, save the snapshot. Use **Next ▶** and **◀ Back** to move through the tour and **Close tour** to stop. The practice project stays open, so you can keep experimenting.

![Step 3 of the tour, on the practice project](images/practice-changes.png)

The practice project lives in Sherpa's own data folder (see Chapter 30), away from your real work. Nothing in it matters: change it, break it, delete it. **Help ▸ Guided tour** opens it again with the tour. **Help ▸ Start the practice project again** throws it away and makes a fresh one.

## 4. The main window

![The main window, showing step 3 with a changed file selected](images/changes.png)

The window has five areas.

**The toolbar** (top), from left to right:

- **Open project…** goes to step 1, where you create, copy or open a project.
- **Branch: main** shows the branch you are on. Click it to go to step 2.
- **Refresh** reads the project again. You rarely need it: Sherpa notices changes to your files by itself, and refreshes whenever you switch back to its window.
- **Level** chooses Basecamp, Trekker, Climber or Summit.
- **Undo last action** reverses the last thing Sherpa did to your project, where Git allows it. Its label says what it would undo, for example *Undo: Save snapshot*. Chapter 6 explains how it works.
- **Command log** shows or hides the log at the bottom.
- **Settings** sets your name and email.
- **Help** opens the welcome window, the guided tour, this guide (online) and *About*.

**The workflow rail** (left) lists the steps. Each step can show a badge underneath, such as *2 changed* or *↑1* (one snapshot not shared yet). The **▶** marks the step Sherpa suggests next, worked out from the state of your project. If you have unsaved changes it points at *Pick what to save*. With picked changes it points at *Save a snapshot*. With snapshots not yet shared it points at *Share & update*. During a conflict it points at *Combine work*. At Trekker level and above, an **Advanced** entry at the bottom opens the advanced drawer (Part III).

**The step workspace** (centre) holds the lists, buttons and viewers for the selected step. Each step begins with a short explanation, as long or short as your level asks for.

**The help panel** (right) explains whatever you point at or select. Hover over anything, or move through the window with the **Tab** key, and the panel says what it does, the Git command it will run, and whether that can be undone. Underlined words are Git terms: click one to read its glossary entry, and **Glossary** at the bottom lists them all. You never need the mouse to read help: keyboard focus shows it too.

**The command log** (bottom) records every Git command Sherpa runs for you and what Git replied, with the exit code and the time taken. Background checks that succeed are kept out of the log so it stays readable. It is the easiest way to learn real Git: watch what each button does.

**The banner.** When your project is in a notable situation, a coloured banner appears above the workspace. It explains the situation and offers one or two buttons. Situations include a merge stopped by a conflict, a half-finished rebase or revert, a "detached HEAD" (you are looking at an old snapshot rather than a branch), your branch and the online copy having both moved on, and a bisect in progress.

![A banner during a conflict](images/conflict.png)

## 5. The four levels

The level controls three things: **how much the help says**, **how often Sherpa asks before acting**, and **which tools are shown**.

| | **Basecamp** | **Trekker** | **Climber** | **Summit** |
|---|---|---|---|---|
| Who it's for | You've never used version control | You know the basics and are still learning | You use Git every day | You're an expert |
| Help text | Plain words: what happens, an everyday comparison, what changes, what doesn't, how to undo | Two or three sentences, the command, linked terms | One line and the command | The command |
| Asks before | anything that changes something | anything that touches the online copy, and anything risky | only risky (destructive) actions | only risky actions, and you may switch even those off one by one |
| "Don't ask again" | not offered | not offered | for ordinary actions | for every action, including destructive ones |
| Tools | the eight workflow steps, conflict help | + rename and delete branches, fix the last snapshot, merge, reverse a snapshot, stash, labels (tags) | + rebase, cherry-pick, line staging, reset, recent positions (reflog), remotes, .gitignore and settings editors | + interactive rebase, bisect, worktrees, submodules, command box |

Here is the same button, *Add to the next snapshot*, explained at Basecamp and at Summit:

| Basecamp | Summit |
|---|---|
| ![Help at Basecamp](images/help-level1.png) | ![Help at Summit](images/help-level4.png) |

**Which level should I choose?** Start lower than you think. The extra help costs nothing, and you can move up as soon as it starts to feel slow. Higher levels show more tools, and fewer questions mean fewer chances to stop and think before something risky. Some situations, such as conflicts, are explained fully at every level whenever they happen.

## 6. How Sherpa for Git keeps you safe

### 6.1 Confirmation cards

![A confirmation card at Basecamp](images/confirm-basecamp.png)

When an action needs confirming at your level, a **confirmation card** appears. It says, in your level's words, what is about to happen, what will change and what won't, shows the exact Git command, and says how to undo it, or warns plainly when it **cannot** be undone (for example, after sharing snapshots online). Press the action button to go ahead, or **Cancel**.

Actions that can lose work, such as *Throw away changes*, are marked in red. They always ask first, at every level, unless at Summit you tick *Don't ask again* for that particular action.

![Confirming a destructive action at Climber level](images/confirm-discard-climber.png)

### 6.2 Automatic backups

Before any action that could destroy work, Sherpa saves a hidden backup:

- **Uncommitted changes** (for example before *Throw away changes* or a hard reset) are saved as a stash-like snapshot under a private name, `refs/gitsherpa/backup/<date-time>-<action>`. These backups live only in your repository. They are never pushed online and don't appear in your history or branch list.
- Before the very first snapshot of a project, Git has nothing to attach a backup to, so the files are copied to `.git/gitsherpa/backup` instead.
- Deleted stash entries and labels are pinned the same way, so Undo can bring them back.

Backups are removed automatically after **30 days**, each time you open the project.

### 6.3 Undo last action

**Undo last action** reverses the last thing Sherpa did, using the method that fits:

| You did… | Undo… |
|---|---|
| picked or un-picked files or lines | puts the "next snapshot" list back exactly as it was |
| saved a snapshot | takes the snapshot back out, keeping all its changes picked (`reset --soft`) |
| threw away changes, or did a hard reset | restores the files from the automatic backup |
| got updates, merged, reversed, rebased, cherry-picked | moves the branch back to where it was, keeping any later edits (`reset --keep`) |
| resolved a conflicted file | puts the conflict back so you can choose again |
| created, renamed or deleted a branch or label; deleted a stash entry; changed a remote or a setting | restores it |

Undo is careful. If your project has changed since the action, for example because you made a snapshot from the command line in between, Undo refuses rather than guess, and explains why. Undo also stops at actions that cannot be reversed, such as *Share my snapshots*: once something has been sent online, other people may already have it. Undo then explains this instead of quietly reaching past it to something older.

For anything else, the **Recent positions** tab (Chapter 19) is the full safety net. Git remembers every place your branch has been for months, so a "lost" snapshot can almost always be found again.

### 6.4 What Sherpa for Git never does

- It never uses `git push --force`. When a push has to replace history, it uses `--force-with-lease`, which refuses if someone else has pushed in the meantime.
- It never stores passwords or tokens. Signing in goes through Git's own credential helpers or your SSH agent (§12.2).
- It sends nothing over the network itself: no telemetry, no update checks. The only network traffic is what Git does when you clone, check for updates, get updates or share.

---

# Part II — The everyday workflow

The eight steps in the rail follow the order of a normal day's work. You don't have to visit them in order. The rail is there so you always know where you are and what usually comes next.

```
 1 Get a project ─► 2 Choose a branch ─► 3 Make changes ─► 4 Pick what to save ─► 5 Save a snapshot ─► 6 Share & update
                                               ▲                                                            │
                                               └──────────────────────── repeat ────────────────────────────┘
 7 Combine work: when two lines of work need to come together        8 Look back & undo: any time
```

## 7. Step 1: Get a project

![Step 1 with no project open](images/main-empty.png)

Everything starts with a project folder that Git looks after. Step 1 offers three ways to get one, and lists your **recent projects** underneath (double-click one to open it).

### 7.1 Create a new project

**Create a new project** asks for a folder and runs `git init` there. Use it for a brand-new piece of work, or for an existing folder of files you want Git to start looking after: the files stay exactly where they are, and Git adds its hidden `.git` folder. Nothing is shared online until you choose to (step 6).

*Tip:* before your first snapshot, think about files that should never be in history: passwords, `.env` files, build output, large videos. At Climber level, *Advanced ▸ Ignore & settings* has starter `.gitignore` templates (Chapter 23). At lower levels, simply don't pick those files.

### 7.2 Copy a project from the internet (clone)

![The clone window](images/clone.png)

**Copy a project from the internet** downloads an existing repository with its whole history. Paste the project's web address, for example `https://github.com/someone/project.git`. On GitHub, the green **Code** button shows it. Choose the folder to put the copy in. Sherpa suggests a name for the new folder from the address, and shows exactly where the copy will go. A progress window shows Git's progress and has a **Cancel** button.

For a private repository, Git will need to sign you in. See Connecting to GitHub (§12.2).

### 7.3 Open a project on this computer

**Open a project on this computer** opens a folder that is already a Git repository, for example one you cloned on the command line. You can pick any folder inside the project: Sherpa finds the top. If the folder isn't a Git project, it says so.

## 8. Step 2: Choose where to work (branches)

![Step 2: branches](images/branches.png)

A **branch** is a separate line of work. Every project starts with one, usually called `main`. Making a new branch before you try something means the main version stays safe: if the idea works, you combine it in (step 7); if it doesn't, you switch back and delete the branch.

- **Start a new branch**: type a name (short, no spaces, for example `new-recipes` or `fix-timer`) and press the button. You are moved onto the new branch straight away, and your uncommitted changes come with you.
- **Switch to another branch**: select a branch in the list and press the button. The files in your folder change to match that branch. If you have unsaved changes that would be overwritten, Git refuses. At Trekker level and above, Sherpa offers to *put your changes aside* (stash them), switch, and tell you how to bring them back.
- **Rename a branch** (Trekker): select it and type the new name.
- **Delete a finished branch** (Trekker): deletes a branch whose work is already combined into your current branch. Git refuses to delete a branch with unmerged snapshots, so nothing is lost. Deleting can be undone.

The list marks the current branch with ▶ and shows, for each branch, its online partner and how many snapshots it is ahead or behind.

## 9. Step 3: Make changes

You edit your files with whatever programs you normally use: a text editor, an IDE, a word processor. Sherpa watches the project folder and lists every file that differs from the last snapshot:

- **(changed)**: an existing file was edited;
- **(new)**: a file Git has never seen (Git calls this *untracked*);
- **(deleted)**: a file from the last snapshot is gone;
- **(renamed)**: Git spotted a move;
- **(conflict)**: see step 7.

Click a file to see **exactly what changed** in the viewer on the right. Lines starting with `+` and shown in green were added. Lines with `-` in red were removed. The `@@ -1,3 +1,4 @@` lines say where in the file each block of changes sits. Program code is colour-highlighted for about twenty languages. Tick **Side by side** to see the old version on the left and the new one on the right.

Buttons:

- **Open in editor** opens the selected file in your system's default program for it. **Open project folder** opens the folder in your file manager.
- **Throw away changes** puts the selected changed files back to how they were in the last snapshot. This is the one everyday action that destroys work, so it is red and always confirms. A backup is taken first, so **Undo last action** brings your changes back.
- **Move new file to trash** sends a new (untracked) file to your system's Trash or Recycle Bin, where you can restore it the usual way.
- **Refresh** reads the folder again, if a change hasn't appeared yet.

## 10. Step 4: Pick what to save

![Step 4: picking changes for the next snapshot](images/stage.png)

A snapshot doesn't have to include every change you've made. Here you **pick** the changes that belong together. Git calls this *staging*, and the picked set is the *index*. The left list holds changes not yet picked. The right list holds the ones that will go into the next snapshot.

- **Add to the next snapshot** moves the selected files to the right. Select several with Ctrl-click or Shift-click.
- **Take out of the next snapshot** moves them back. Your edits are untouched: only the choice changes.
- **Add everything** picks every change, including new and deleted files.

Click a file in either list to see its changes. On the right-hand list, the viewer shows exactly what will be saved.

**Why pick at all?** Good snapshots each do one thing: "Fix the timer rounding", not "Fix timer, add recipes, tidy README". When something breaks later, small focused snapshots are much easier to understand and to reverse. If you changed two unrelated things, pick and save one, then pick and save the other.

At Climber level you can pick **individual lines** of a file (Chapter 16).

## 11. Step 5: Save a snapshot

![Step 5: writing the snapshot message](images/commit.png)

The top list shows what will be saved. Write a message and press **Save snapshot**.

**Writing a good message:**

- The **summary** is one short line, ideally under 50 characters (Sherpa shows a counter), saying what the snapshot does, written as an instruction: *"Add a chai recipe"*, *"Fix timer showing 60 seconds"*.
- The optional **details** box, separated from the summary by a blank line in Git's records, says *why*: what problem this solves, what you tried, anything a reader in a year's time will want to know.

**The first time** you save a snapshot, if Git doesn't know your name and email, Sherpa asks for them (§3).

![Name and email, asked before the first snapshot](images/identity.png)

**Nothing picked?** If you press Save with nothing in the list but you have changes, Sherpa offers to add everything first.

**Fix the last snapshot** (Trekker): tick *Fix the last snapshot instead of saving a new one* to replace the most recent snapshot with one that includes the current picks and the new message. Use it for a typo or a forgotten file. If that snapshot has already been shared online, Sherpa warns you: replacing shared history causes trouble for everyone who already has it. Making a new snapshot is the safer fix.

Undo last action takes a snapshot back out, leaving all its changes picked, ready to save again.

## 12. Step 6: Share & update

![Step 6 with one snapshot waiting to be shared](images/sync.png)

Snapshots stay on your computer until you send them to an **online copy** (a *remote*). This step shows which online copy the project uses (normally called `origin`), which branch yours is paired with, and how far apart they are: *↑2* means two of your snapshots haven't been shared, *↓3* means three of the online copy's snapshots haven't reached you.

- **Check for updates** (`git fetch`) asks the online copy what's new without changing any of your files. The ahead/behind counts then show what's waiting.
- **Get updates** (`git pull`) brings the online snapshots down and combines them with yours. If you and someone else changed the same lines, this can stop with a conflict, which step 7 resolves.
- **Share my snapshots** (`git push`) sends your snapshots up.
- **Publish this branch** appears for a branch that has no online partner yet. It sends the branch and pairs the two, so later shares and updates know where to go.

Sherpa helps when things go wrong:

- **"The online copy has snapshots you don't have."** Someone (perhaps you, from another computer) shared first, and Git won't overwrite their work. Sherpa offers to **get the updates, then share**.
- **"Unrelated histories."** This usually means you created the project on GitHub *with* a README or licence file, and separately created it on your computer. Sherpa offers to **combine them** (`--allow-unrelated-histories`).
- **Sign-in problems** are explained, with a pointer to the next section.

### 12.1 Connect to an online copy

![A project with no online copy yet](images/sync-connect.png)

A project you created yourself has no online copy until you connect one. **Connect to an online copy** asks for the web address of an *empty* repository and adds it as `origin`. Then **Publish this branch** sends your work up for the first time.

### 12.2 Connecting to GitHub

This section walks through putting a project on GitHub for the first time, and signing in. GitLab, Codeberg and Bitbucket work the same way, with different menus.

**1. Create an empty repository on GitHub.** Sign in at <https://github.com>, click **+** (top right) ▸ **New repository**, give it a name, choose Public or Private, and **leave every "Initialize this repository with…" box unticked** (no README, no .gitignore, no licence). An empty repository joins your existing project cleanly. If you did tick one, that's fine: when you first share, Sherpa will report *unrelated histories* and offer to combine them.

**2. Copy its address.** GitHub shows a *Quick setup* page. Choose **HTTPS** (simplest) or **SSH** (see below) and copy the address. It looks like `https://github.com/your-name/recipes.git` or `git@github.com:your-name/recipes.git`.

**3. Connect and publish.** In Sherpa, step 6 ▸ **Connect to an online copy**, paste the address, then **Publish this branch**.

**4. Sign in.** GitHub has to know it's you. There are two ways.

#### Option A: HTTPS (recommended for most people)

GitHub does **not** accept your account password for Git. You need either *Git Credential Manager*, which signs you in through your browser, or a *personal access token*.

- **Windows:** Git for Windows includes Git Credential Manager. The first time you share, a GitHub sign-in window or browser page appears. Sign in once, and it remembers you. Nothing more to do.
- **Linux:** install Git Credential Manager (<https://github.com/git-ecosystem/git-credential-manager>) for browser sign-in. Alternatively, use a personal access token with a credential helper to remember it:
  1. On GitHub: your picture ▸ **Settings** ▸ **Developer settings** ▸ **Personal access tokens** ▸ **Fine-grained tokens** ▸ **Generate new token**. Give it access to the repository (or all your repositories) with **Contents: Read and write** permission, and copy the token. It is shown only once.
  2. Tell Git to remember credentials. In a terminal: `git config --global credential.helper store` saves them in a plain file, `~/.git-credentials`, which is simple but readable by anyone who can read your files. On a desktop with a keyring, `git config --global credential.helper libsecret` is safer, where the helper is installed.
  3. Share from Sherpa. When Git asks, Sherpa shows a **"Git needs to sign in"** window. Enter your GitHub user name, then paste the **token** where it asks for a password. The helper remembers it from then on.

When no credential helper is set for an HTTPS online copy, step 6 shows a hint suggesting one.

Sherpa's sign-in window passes what you type straight to Git and never stores it. Whether it is remembered is up to your credential helper, just as on the command line.

#### Option B: SSH keys

SSH uses a key pair on your computer instead of a password. It suits people who already use SSH.

1. Make a key, if you don't have one: `ssh-keygen -t ed25519 -C "you@example.com"`. Accept the default file and choose a passphrase.
2. Copy the *public* key (`~/.ssh/id_ed25519.pub`) to GitHub: **Settings** ▸ **SSH and GPG keys** ▸ **New SSH key**.
3. Test it: `ssh -T git@github.com` should greet you by name.
4. Use the SSH address (`git@github.com:your-name/recipes.git`) when connecting. If your key has a passphrase and no SSH agent is running, Sherpa's sign-in window asks for the passphrase.

**Already connected with the wrong kind of address?** At Climber level, *Change remote URL* in step 6 switches between HTTPS and SSH (Chapter 20).

## 13. Step 7: Combine work, and resolving conflicts

### 13.1 Merging a branch (Trekker)

When the work on a branch is finished, switch to the branch you want to bring it *into* (usually `main`), select the finished branch here, and press **Bring in another branch** (`git merge`). If the two lines of work changed different things, Git combines them automatically and records a merge snapshot. Undo can reverse a merge.

At Climber level, **Rebase onto** is offered as well (Chapter 17).

### 13.2 What a conflict is

A **conflict** happens when the two sides changed *the same lines* differently. For example, you changed "2 tsp sugar" to "2 tsp honey" while your colleague changed it to "1 tsp sugar". Git won't guess which is right, so it stops and asks you. Conflicts can come from merging a branch, from **Get updates**, and from reversing or copying snapshots. They are normal and nothing is lost: both versions are kept until you choose.

### 13.3 Resolving a conflict, step by step

![The guided conflict resolver](images/conflict.png)

When a conflict happens, the banner explains it and the rail points at step 7, at every level. In step 7:

1. **Pick a file** from *Files with clashes*.
2. **Compare.** *Yours (this branch)* shows your version of the file and *Theirs (coming in)* shows the other side.
3. **Choose:**
   - **Keep my version** or **Keep their version** takes one side for the whole file; or
   - **Edit the result** in the lower box. Git has written both versions into the file between markers:
     ```
     <<<<<<< HEAD
     - 2 tsp honey
     =======
     - 1 tsp sugar
     >>>>>>> less-sugar
     ```
     Edit it so it reads the way you want (perhaps `- 1 tsp honey`), delete the three marker lines, and press **Save result and mark as fixed**. If marker lines remain, Sherpa warns you before saving.
4. **Repeat** for every file in the list.
5. **Finish combining** records the merge. Or, at any point, **Cancel the merge** puts everything back exactly as it was before you started.

If one side deleted a file the other side changed, the choice is simply keep the changed file or keep the deletion.

Each choice can be undone with **Undo last action**, which restores the conflict for that file.

The same tools finish or cancel a stopped **revert** ("Finish reversing", "Cancel reversing"), **cherry-pick** and **rebase**. They appear whenever one of these is in progress, even one started outside Sherpa.

## 14. Step 8: Look back & undo

![History with a merged branch](images/history.png)

Step 8 shows the history: every snapshot on your branch, newest first, with who saved it and when. The coloured graph on the left shows how branches split off and joined again. Labels show where branches (green, ▶ marks yours) and tags (purple) point. Tick **Show all branches** to include every branch. Long histories load 500 snapshots at a time, and **Show older snapshots** loads more.

Click a snapshot to see its full message, author, date and ID, and the files it changed. Click a file to see what changed in it.

- **Reverse a snapshot** (Trekker, `git revert`) makes a *new* snapshot that undoes the selected one, leaving history intact. It is the safe way to undo something that has already been shared.
- At Climber level: **Copy this snapshot here** (cherry-pick) and **Move branch here…** (reset). At Summit: **Rewrite history after this…** (interactive rebase). See Part III.

**Undo last action** (in the toolbar) is the quick way to reverse what you just did. *Reverse a snapshot* is for undoing older work.

---

# Part III — Advanced tools

Part III covers what appears at Trekker, Climber and Summit levels: the **Advanced** entry at the bottom of the rail, and extra buttons in the workflow steps. Each tool shows the help for its level, so this part concentrates on *when* and *why* to use them.

![The Advanced drawer at Summit level](images/adv-stash.png)

## 15. Stash and labels (Trekker)

The **Stash & labels** tab has two halves.

**Put changes aside (stash).** Sometimes you're halfway through something and need a clean folder: to switch branch, to get updates, or to try a quick fix. **Put changes aside** saves all your uncommitted changes, including new files, with an optional note, and puts your folder back to the last snapshot. The list shows everything put aside, newest first. **Bring back (keep copy)** re-applies the selected entry and keeps it in the list. **Bring back (remove copy)** re-applies it and removes it from the list. **Delete put-aside changes** removes an entry (it is pinned by a backup first, so Undo can restore it).

**Labels (tags).** A tag is a permanent name for one snapshot, typically a release: `v1.0`, `first-printed-edition`. **Label this snapshot** labels the current snapshot, with a message. **Share a label** sends it to the online copy, because tags aren't shared automatically. **Remove a label** deletes it locally (Undo restores it).

## 16. Line-by-line staging (Climber)

In step 4, select some lines in the diff viewer of a changed file and press **Stage selected lines**. Only those lines are picked. Lines you didn't select stay as unpicked changes. With no selection, the button picks the whole block of changes (the *hunk*) under the cursor. **Unstage selected lines** does the reverse, from the picked side.

This is how you split one messy editing session into several clean snapshots. A brand-new file is always picked whole.

## 17. Rebase, cherry-pick and moving a branch (Climber)

**Rebase onto** (step 7) replays the snapshots of your current branch on top of another branch, as if you had started your work from its latest snapshot. The result is a straight history without a merge snapshot. Rebase *rewrites* your snapshots: never rebase snapshots that others already have.

If a rebase stops with a conflict, the step 7 resolver handles it. Note that during a rebase the sides are reversed in Git's own terms. Sherpa corrects for this, so *Yours* is still your work. **Continue rebase**, **Skip this snapshot** and **Abort rebase** finish, skip or cancel it.

**Copy this snapshot here** (step 8, cherry-pick) applies the changes of the selected snapshot, typically from another branch, onto your current branch as a new snapshot. Useful for bringing one fix across without merging a whole branch.

**Move branch here…** (step 8, reset) moves your current branch back (or forward) to the selected snapshot. A window asks what to do with the changes in between:

- **Keep everything staged** (`--soft`): the changes stay picked, ready to save again as one snapshot. A neat way to squash your last few snapshots.
- **Keep the changes in my files, unstaged** (`--mixed`).
- **Discard** (`--hard`): your folder becomes exactly that snapshot. Destructive: uncommitted work is backed up first, and Undo can restore it.

Every reset can be undone with **Undo last action**.

## 18. Interactive rebase: rewriting history (Summit)

![The interactive rebase list](images/interactive-rebase.png)

Select a snapshot in step 8 and press **Rewrite history after this…**. A window lists every snapshot after it, oldest at the top. For each one choose:

- **pick**: keep it as it is;
- **reword**: keep it, with a new message (you type it in the window);
- **squash**: fold it into the snapshot above, combining both messages;
- **fixup**: fold it into the snapshot above, dropping its message;
- **drop**: remove it.

Drag rows, or use ▲ ▼, to change the order. **Rewrite** runs the rebase. Conflicts go to step 7 as usual, and Undo reverses the whole rewrite. Ranges containing merge snapshots are refused, because a plain rebase would flatten them. As with any rebase, only rewrite snapshots you haven't shared.

## 19. Recent positions: the reflog (Climber)

![Recent positions](images/adv-reflog.png)

Git keeps a private diary of every position your `HEAD` (your current snapshot) has had: every snapshot, switch, reset, rebase and merge, for about 90 days. The **Recent positions** tab lists it, newest first.

It is the ultimate safety net. If a snapshot seems lost (after a reset, a rebase gone wrong, or a deleted branch), find the line from just before the mistake, select it and press **Create a branch here**. That brings the lost work back under a new branch name. You can also select a position and move your branch there with a reset.

## 20. Managing remotes (Climber)

At Climber level, step 6 also lists every remote with its address, and offers **Add remote** (a second online copy, for example a colleague's fork called `upstream`), **Rename remote**, **Change remote URL** (for example to switch from HTTPS to SSH, or after a repository moves) and **Remove remote**. All four can be undone.

## 21. Bisect: finding the snapshot that broke something (Summit)

![The bisect assistant](images/adv-bisect.png)

Something worked a while ago and is broken now, with dozens of snapshots in between. **Bisect** finds the culprit by halving the range each time: with 100 snapshots it takes about 7 tests.

1. In *Advanced ▸ Bisect*, enter a **bad** snapshot (default `HEAD`, the current one) and a **good** one, where you know it worked (a snapshot ID, tag or branch name, or pick one in history). Press **Start bisect**.
2. Sherpa checks out a snapshot halfway between them. Test it: run the program, build the document, whatever shows the problem.
3. Press **Good** or **Bad**, or **Skip** if this snapshot can't be tested. The tab shows Git's progress, such as *Bisecting: 3 revisions left to test after this (roughly 2 steps)*, and the banner reminds you a bisect is running.
4. When Git has narrowed it down, Sherpa shows *the first bad snapshot*. Look at it in step 8.
5. **End bisect** returns you to where you started.

## 22. Worktrees and submodules (Summit)

**Worktrees** let one repository have several working folders at once, each on its own branch: for example, keep `main` building in one folder while you work on a feature in another, with no switching or stashing. *Add worktree* takes a folder and an existing or new branch. *Open in Sherpa* opens the selected worktree. *Remove worktree* deletes the folder after checking it has no unsaved changes.

**Submodules** embed another repository inside yours at a fixed snapshot: a shared library, say. *Add submodule* takes its address and a folder. *Update submodules* (`update --init --recursive`) fetches them all at the recorded snapshots, which you need after cloning a project that uses submodules.

## 23. .gitignore and settings (Climber)

![The .gitignore and settings editors](images/adv-ignore.png)

**.gitignore** lists files Git should never offer to save: build output, editor junk, passwords. One pattern per line: `*.log` ignores every `.log` file, `build/` ignores the `build` folder, `!keep.log` makes an exception, and `#` starts a comment. Choose a **template** for your language or tools (Python, Node, Java, C/C++, Arduino/PlatformIO, KiCad, LaTeX, macOS, Windows, Linux, VS Code, JetBrains, and *Secrets*, which we recommend for every project), press **Add**, review the lines, then **Save .gitignore**. The *.gitignore* file itself should be saved in a snapshot so everyone shares it.

Ignoring a file that is already in history doesn't remove it from history. It only stops new changes being offered.

**Settings** lists Git's configuration for this repository (*local*) and for your user (*global*). Select a setting to edit it, or type a key and value and press **Set setting**. **Remove setting** deletes it. Useful ones: `pull.rebase` (`true` to rebase instead of merge when getting updates), `core.autocrlf` (line endings on Windows), `init.defaultBranch`, `user.email` for one project only. Changes can be undone.

## 24. The command box (Summit)

![The command box](images/adv-command.png)

For anything Sherpa doesn't have a button for, type a Git command in the **Command box**, without the leading `git` (for example `log --oneline -5` or `shortlog -sn`), and press **Run command**. Quoting works as in a shell. The output appears below and in the command log.

The command box can do anything Git can, including destructive things, and Sherpa can't know what a typed command will do. So Undo can't reverse it, and says so. Recent positions (Chapter 19) remains your safety net.

---

# Part IV — Reference

## 25. Troubleshooting

### Sherpa for Git says Git is not installed

Install Git (§2.1). On Windows, restart Sherpa after installing so it sees the new `PATH`. Check in a terminal that `git --version` works. If Git is installed somewhere unusual, make sure its folder is on your `PATH`.

### A change I made doesn't appear

Sherpa refreshes when files change and whenever you come back to its window. Press **Refresh** to force it. If the file still doesn't appear, it may be ignored by a `.gitignore` pattern (Chapter 23).

### "Please tell me who you are"

Git has no name and email for you. Use **Settings** in the toolbar (§3).

### Sharing fails with an authentication error

See Connecting to GitHub (§12.2). The usual causes: using your GitHub password instead of a token, a token without *Contents: Read and write* permission or past its expiry date, or an SSH key that isn't added to your account.

### Sharing is rejected: the online copy has new snapshots

Someone shared first. Use **Get updates**, which Sherpa offers automatically, then share again.

### "Refusing to merge unrelated histories"

The online repository was created with its own first snapshot (a README or licence). Accept Sherpa's offer to combine them (§12).

### Dubious ownership

Git refuses to work in a repository owned by a **different user account** from the one you're signed in as, with a message like:

```
fatal: detected dubious ownership in repository at '/media/usb/project'
```

This is a security feature. A repository's settings can make Git run programs, so Git won't trust a folder someone else controls. It commonly happens with:

- external drives and USB sticks (FAT32 and exFAT drives have no owners, and NTFS drives keep the owner from another computer);
- a project copied from another user account or from a backup;
- network shares, Windows Subsystem for Linux paths, or folders created with administrator rights.

If you trust the folder, tell Git it's safe. In a terminal (or in Sherpa's command box at Summit level):

```sh
git config --global --add safe.directory "/media/usb/project"
```

On Windows, use forward slashes: `git config --global --add safe.directory "D:/projects/recipes"`. Then open the project again. Only do this for folders you trust. Alternatively, fix the ownership of the folder so it belongs to your account.

### Line endings make every line look changed (Windows)

The files were saved with different line endings (Windows CRLF against Unix LF). Set `core.autocrlf` to `true` on Windows (Chapter 23), or agree a `.gitattributes` with your team.

### A rebase, merge, revert or cherry-pick is "in progress" and I don't know why

It was probably started outside Sherpa, or Sherpa was closed in the middle. The banner offers to continue or cancel. Cancelling returns everything to how it was before it started.

### I lost a snapshot

Look in **Recent positions** (Chapter 19), and use *Create a branch here* on the line just before things went wrong. The automatic backups (§6.2) cover uncommitted changes thrown away through Sherpa in the last 30 days. At Summit, `log --all --oneline refs/gitsherpa/backup` in the command box lists them.

### Something else is wrong

The command log shows exactly what Git was asked and what it replied. Copy it into a bug report at <https://github.com/rajivtctech/GitSherpa/issues>. Before posting, remove anything private, such as file names or addresses.

## 26. Error messages explained

When Git fails, Sherpa translates the message into plain language at your level. The original message is always in the command log. These are all the situations it recognises:

<!-- BEGIN GENERATED: errors -->

**Unrelated histories.** Your project and the online project were started separately, so Git doesn't know how they fit together. This often happens when the GitHub project was created with a README file. Sherpa can combine them for you.  
*In short:* Unrelated histories: retry with --allow-unrelated-histories.

**Push rejected.** The online copy has new snapshots you don't have yet (perhaps from another computer or a teammate), so Git won't overwrite them. Get the updates first, then share again. Sherpa can do both for you.  
*In short:* Rejected: non-fast-forward. Pull/rebase first.

**Divergent.** Both you and the online copy have new snapshots, and Git needs to know how to combine them. Sherpa normally chooses for you. Try "Get updates" again.  
*In short:* Divergent: set pull.rebase or pass --no-rebase/--rebase.

**Merge conflict.** Some of the same lines were changed in two places, and Git needs you to choose what to keep. The files involved are marked "conflict". You can cancel and go back to how things were ("Cancel the merge"), or resolve them in step 7.  
*In short:* Conflicts: resolve, or abort.

**No upstream.** This branch hasn't been put online yet, so there's nowhere to share it or get updates from. Use "Publish this branch" first.  
*In short:* No upstream: push -u.

**No remote.** This project isn't linked to an online copy yet. Use "Connect to an online copy" and paste the address of an empty project you created (for example on GitHub).  
*In short:* No remote configured.

**Remote exists.** This project is already linked to an online copy called "origin".  
*In short:* Remote exists.

**Unresolved index.** A combination is still half-finished. Sort out the clashing files in step 7 and click Finish (or cancel it) before doing this.  
*In short:* Unmerged paths / MERGE_HEAD exists.

**Tag exists.** There's already a label with that name. Choose a different name.  
*In short:* Tag exists.

**No stash.** That put-aside entry isn't there any more. The list will refresh.  
*In short:* No such stash entry.

**Nothing to merge.** Nothing to bring in: you already have everything from that branch.  
*In short:* Already up to date.

**Identity.** Git needs to know your name and email before it can save a snapshot. They are written on every snapshot so others know who made it. Sherpa will ask you for them now. You only do this once.  
*In short:* user.name / user.email not configured.

**Nothing to commit.** There is nothing picked to save yet. Go to step 4, "Pick what to save", add the files you want, then come back and save.  
*In short:* Index is empty: nothing to commit.

**Would overwrite.** Git stopped to protect your unsaved changes. Doing this would overwrite edits you haven't saved in a snapshot yet. Save a snapshot of them first (steps 4 and 5), or throw them away in step 3, then try again.  
*In short:* Local changes would be overwritten. Commit, stash, or discard first.

**Branch exists.** There is already a branch with that name. Choose a different name, or switch to the existing branch instead.  
*In short:* Branch already exists.

**Bad branch name.** That name can't be used for a branch. Use letters, numbers, dashes and slashes, with no spaces, for example `fix-login` or `feature/menu`.  
*In short:* Invalid ref name (see git check-ref-format).

**Branch not merged.** This branch has snapshots that aren't anywhere else yet, so deleting it would lose them. Git refused, to keep your work safe. Combine it into another branch first.  
*In short:* Unmerged commits: -d refused (use -D to force).

**Delete current branch.** You can't delete the branch you are working on. Switch to another branch first.  
*In short:* Branch is checked out.

**Auth.** The server didn't accept who you are. For GitHub over HTTPS you need a personal access token or Git Credential Manager. For SSH you need an SSH key added to your account. See "Connecting to GitHub" in the User Guide.  
*In short:* Auth failed: check credential helper / SSH agent.

**Repo not found.** Nothing was found at that address. Check the web address is typed correctly. If the project is private, you may need to sign in or be given access.  
*In short:* Remote repository not found (URL or access).

**Destination exists.** There's already a folder with that name in the place you chose. Pick a different folder name, or another location.  
*In short:* Destination exists and is not empty.

**Network.** Sherpa couldn't reach the server. Check that you are connected to the internet and the address is right, then try again.  
*In short:* Network / DNS error.

**Pathspec.** Git couldn't find that file. It may have been moved, renamed or deleted since the list was shown. Sherpa will refresh the list.  
*In short:* Pathspec matched nothing.

**Index lock.** Another program is using Git in this project right now (perhaps a terminal or your editor). Wait a moment and try again. If it keeps happening, close the other program.  
*In short:* index.lock present: concurrent or crashed git process.

**Dubious ownership.** Git won't open this folder because it belongs to a different user account (common on shared or external drives). If you trust it, Git can be told it's safe. See "Dubious ownership" in the User Guide.  
*In short:* Ownership check failed (safe.directory).

**Not a repo.** This folder isn't a Git project yet, so there is no history to show. Use step 1 to open a different folder, or to start keeping history for this one.  
*In short:* Not a git repository.


<!-- END GENERATED: errors -->

## 27. Every button: command reference

Every action Sherpa can perform, by step, with the level it first appears at, the Git command it runs (with example values in `<angle brackets>`), what it changes, and how it can be undone.

<!-- BEGIN GENERATED: actions -->

#### Step 1: Get a project

| Button | From level | Git command | Changes | Undo |
|---|---|---|---|---|
| Copy a project from the internet | Basecamp | `git clone --progress <url> <folder>` | this computer | Undo last action |
| Create a new project | Basecamp | `git init <folder>` | this computer | Undo last action |
| Open a project on this computer | Basecamp | (no git command) | nothing (read-only) | not needed |

#### Step 2: Choose where to work

| Button | From level | Git command | Changes | Undo |
|---|---|---|---|---|
| Start a new branch | Basecamp | `git switch -c <branch>` | this computer | Undo last action |
| Switch to another branch | Basecamp | `git switch <branch>` | this computer | Undo last action |
| Delete a finished branch | Trekker | `git branch -d <branch>` | this computer | Undo last action |
| Rename a branch | Trekker | `git branch -m <branch> <new-name>` | this computer | Undo last action |

#### Step 3: Make changes

| Button | From level | Git command | Changes | Undo |
|---|---|---|---|---|
| Move new file to trash | Basecamp | (no git command) | this computer | Undo last action |
| Open in editor | Basecamp | (no git command) | nothing (read-only) | not needed |
| Refresh | Basecamp | (no git command) | nothing (read-only) | not needed |
| See what changed | Basecamp | `git diff -- <file>` | nothing (read-only) | not needed |
| Throw away changes ⚠ | Basecamp | `git restore --worktree -- <file>` | this computer | backup + Undo |

#### Step 4: Pick what to save

| Button | From level | Git command | Changes | Undo |
|---|---|---|---|---|
| Add everything | Basecamp | `git add --all` | this computer | Undo last action |
| Add to the next snapshot | Basecamp | `git add -- <file>` | this computer | Undo last action |
| Take out of the next snapshot | Basecamp | `git restore --staged -- <file>` | this computer | Undo last action |
| Stage selected lines | Climber | `git apply --cached --recount -` | this computer | Undo last action |
| Unstage selected lines | Climber | `git apply --cached --reverse --recount -` | this computer | Undo last action |

#### Step 5: Save a snapshot

| Button | From level | Git command | Changes | Undo |
|---|---|---|---|---|
| Save snapshot | Basecamp | `git commit -m <message>` | this computer | Undo last action |
| Set your name and email | Basecamp | (no git command) | this computer | Undo last action |
| Fix the last snapshot | Trekker | `git commit --amend -m <message>` | the online copy | Undo last action |

#### Step 6: Share & update

| Button | From level | Git command | Changes | Undo |
|---|---|---|---|---|
| Check for updates | Basecamp | `git fetch --prune --progress` | nothing (read-only) | not needed |
| Combine with the online project | Basecamp | `git pull --progress --no-rebase --allow-unrelated-histories` | this computer | Undo last action |
| Connect to an online copy | Basecamp | `git remote add origin <url>` | this computer | Undo last action |
| Get updates | Basecamp | `git pull --progress` | this computer | Undo last action |
| Publish this branch | Basecamp | `git push --progress -u origin <branch>` | the online copy | cannot be undone |
| Share my snapshots | Basecamp | `git push --progress` | the online copy | cannot be undone |
| Add remote | Climber | `git remote add <name> <url>` | this computer | Undo last action |
| Change remote URL | Climber | `git remote set-url <name> <url>` | this computer | Undo last action |
| Remove remote | Climber | `git remote remove <name>` | this computer | Undo last action |
| Rename remote | Climber | `git remote rename <name> <new-name>` | this computer | Undo last action |

#### Step 7: Combine work

| Button | From level | Git command | Changes | Undo |
|---|---|---|---|---|
| Cancel the merge | Basecamp | `git merge --abort` | this computer | Undo last action |
| Finish combining | Basecamp | `git merge --continue` | this computer | Undo last action |
| Keep my version | Basecamp | `git checkout --ours -- <file>` | this computer | Undo last action |
| Keep their version | Basecamp | `git checkout --theirs -- <file>` | this computer | Undo last action |
| Mark as fixed | Basecamp | `git add -- <file>` | this computer | Undo last action |
| Bring in another branch | Trekker | `git merge --no-edit <branch>` | this computer | Undo last action |
| Abort rebase | Climber | `git rebase --abort` | this computer | Undo last action |
| Cancel copying | Climber | `git cherry-pick --abort` | this computer | Undo last action |
| Continue rebase | Climber | `git rebase --continue` | the online copy | Undo last action |
| Finish copying | Climber | `git cherry-pick --continue` | this computer | Undo last action |
| Rebase onto | Climber | `git rebase <branch>` | the online copy | Undo last action |
| Skip this snapshot | Climber | `git rebase --skip` | the online copy | Undo last action |

#### Step 8: Look back & undo

| Button | From level | Git command | Changes | Undo |
|---|---|---|---|---|
| Cancel reversing | Basecamp | `git revert --abort` | this computer | Undo last action |
| Finish reversing | Basecamp | `git revert --continue` | this computer | Undo last action |
| Look inside a snapshot | Basecamp | `git show --stat --patch <commit>` | nothing (read-only) | not needed |
| Show history | Basecamp | `git log --oneline --graph --decorate --max-count=500` | nothing (read-only) | not needed |
| Reverse a snapshot | Trekker | `git revert --no-edit <commit>` | this computer | Undo last action |
| Copy this snapshot here | Climber | `git cherry-pick <commit>` | this computer | Undo last action |
| Move branch here (discard changes) ⚠ | Climber | `git reset --hard <commit>` | the online copy | backup + Undo |
| Move branch here (keep changes, unstaged) | Climber | `git reset --mixed <commit>` | the online copy | Undo last action |
| Move branch here (keep everything staged) | Climber | `git reset --soft <commit>` | the online copy | Undo last action |
| Rewrite history after this… | Summit | `git rebase -i <commit>` | the online copy | Undo last action |

#### Advanced drawer

| Button | From level | Git command | Changes | Undo |
|---|---|---|---|---|
| Bring back (keep copy) | Trekker | `git stash apply 'stash@{0}'` | this computer | Undo last action |
| Bring back (remove copy) | Trekker | `git stash pop 'stash@{0}'` | this computer | Undo last action |
| Delete put-aside changes ⚠ | Trekker | `git stash drop 'stash@{0}'` | this computer | backup + Undo |
| Label this snapshot | Trekker | `git tag -a <tag> -m <message>` | this computer | Undo last action |
| List put-aside changes | Trekker | `git stash list` | nothing (read-only) | not needed |
| Put changes aside | Trekker | `git stash push --include-untracked -m <note>` | this computer | Undo last action |
| Remove a label | Trekker | `git tag -d <tag>` | this computer | Undo last action |
| Share a label | Trekker | `git push origin tag <tag>` | the online copy | cannot be undone |
| Create a branch here | Climber | `git branch <branch> <commit>` | this computer | Undo last action |
| Remove setting | Climber | `git config --local --unset <key>` | this computer | Undo last action |
| Save .gitignore | Climber | (no git command) | this computer | Undo last action |
| Set setting | Climber | `git config --local <key> <value>` | this computer | Undo last action |
| Add submodule | Summit | `git submodule add <url> <folder>` | this computer | Undo last action |
| Add worktree | Summit | `git worktree add <folder> <branch>` | this computer | Undo last action |
| Bad | Summit | `git bisect bad` | this computer | Undo last action |
| End bisect | Summit | `git bisect reset` | this computer | Undo last action |
| Good | Summit | `git bisect good` | this computer | Undo last action |
| Remove worktree | Summit | `git worktree remove <folder>` | this computer | Undo last action |
| Run command | Summit | `git <command>` | the online copy | cannot be undone |
| Skip | Summit | `git bisect skip` | this computer | Undo last action |
| Start bisect | Summit | `git bisect start HEAD <commit>` | this computer | Undo last action |
| Update submodules | Summit | `git submodule update --init --recursive --progress` | this computer | Undo last action |

⚠ marks actions that can lose work. Sherpa for Git always confirms them, at every level.

**Undo column:** *not needed*: ; *Undo last action*: This can be undone.; *backup + Undo*: Sherpa saves a backup before doing this. Undo last action brings it back.; *cannot be undone*: This cannot be fully undone once done.

<!-- END GENERATED: actions -->

## 28. Every button, explained

The Basecamp explanation of every action, as the help panel shows it.

<!-- BEGIN GENERATED: action-help -->

#### Get a project

**Copy a project from the internet** (Basecamp and up)
Downloads a project from the internet (for example from GitHub) onto your computer, with its entire history.  
*Think of it as:* Photocopying a whole book, including every earlier draft, and keeping a note of which library it came from so you can fetch new pages later.  
*Changes:* A new folder appears on your computer containing the project files.  
*Leaves alone:* The original online project is not changed in any way. Other folders on your computer are not touched.  
*Undo:* Delete the new folder.  
*Git:* `git clone --progress <url> <folder>`

**Create a new project** (Basecamp and up)
Starts keeping a history for a folder on your computer. From now on you can save snapshots of it.  
*Think of it as:* Putting a fresh, empty photo album next to your project. Nothing is in the album yet. You'll add the first photo when you save a snapshot.  
*Changes:* A hidden folder named `.git` is created inside the folder you pick. That is where the history will live.  
*Leaves alone:* Your files stay exactly as they are. Nothing is uploaded anywhere.  
*Undo:* Delete the hidden `.git` folder and the folder is back to normal.  
*Git:* `git init <folder>`

**Open a project on this computer** (Basecamp and up)
Opens a project on your computer that already has a history, so you can work with it here.  
*Think of it as:* Opening a photo album you already have on the shelf.  
*Changes:* Nothing. Sherpa only reads the project and shows it to you.  
*Leaves alone:* Every file and every saved snapshot stays exactly as it is.  
*Undo:* Nothing to undo. Close it or open another project whenever you like.  

#### Choose where to work

**Start a new branch** (Basecamp and up)
Starts a separate line of work with its own name, and moves you onto it, so you can try something without disturbing the main version.  
*Think of it as:* Photocopying your essay to try a bold rewrite on the copy. If it works, you'll bring the changes back. If not, the original is untouched.  
*Changes:* A new branch name is created and becomes your current branch. New snapshots will go onto it.  
*Leaves alone:* Your files stay exactly as they are, including changes you haven't saved yet. The main branch is not changed.  
*Undo:* Switch back to your previous branch. The new one can be deleted later.  
*Git:* `git switch -c <branch>`

**Switch to another branch** (Basecamp and up)
Moves you to a different line of work. Your files change to match that branch.  
*Think of it as:* Swapping one notebook on your desk for another. Each one keeps its own pages.  
*Changes:* The files in your project folder change to the versions on the branch you pick.  
*Leaves alone:* Nothing is lost. Each branch keeps all its own snapshots. Sherpa won't let unsaved changes be overwritten without asking.  
*Undo:* Switch back to the branch you were on.  
*Git:* `git switch <branch>`

**Delete a finished branch** (Trekker and up)
Removes a branch name whose work has already been [merged](#glossary-merge). Git refuses if the branch has snapshots that exist nowhere else, so this is safe.  
*Git:* `git branch -d <branch>`

**Rename a branch** (Trekker and up)
Gives a [branch](#glossary-branch) a new name on your computer. If it has already been [pushed](#glossary-push), the old name stays on the [remote](#glossary-remote) until you publish the new name and delete the old one there.  
*Git:* `git branch -m <branch> <new-name>`

#### Make changes

**Move new file to trash** (Basecamp and up)
Removes a brand-new file you don't want, by moving it to your computer's trash or recycle bin.  
*Think of it as:* Dropping a sheet you never filed into the wastepaper basket. You can still fish it out until the basket is emptied.  
*Changes:* The file disappears from your project folder and appears in the trash.  
*Leaves alone:* Other files and your saved snapshots are not touched.  
*Undo:* Restore the file from your computer's trash or recycle bin.  

**Open in editor** (Basecamp and up)
Opens the file in the program you normally use to edit it, so you can make changes.  
*Think of it as:* Taking a page out of the folder to write on it.  
*Changes:* Nothing by itself. Whatever you edit and save in that program will then show up here as a change.  
*Leaves alone:* Sherpa doesn't change the file. Your saved history is never affected by editing.  
*Undo:* Close the editor without saving. If you saved by mistake, use "Throw away changes".  

**Refresh** (Basecamp and up)
Checks the project folder again so the lists show your latest changes.  
*Think of it as:* Glancing at your desk again to see what's on it now.  
*Changes:* Nothing. Sherpa just takes a fresh look.  
*Leaves alone:* Everything stays as it is.  
*Undo:* Nothing to undo.  

**See what changed** (Basecamp and up)
Shows you exactly what you've changed since the last snapshot, line by line.  
*Think of it as:* A teacher's red pen: crossed-out lines show what you removed, new lines in the margin show what you added.  
*Changes:* Nothing. This only shows you information.  
*Leaves alone:* Everything. Your files and history are not touched.  
*Undo:* Nothing to undo.  
*Git:* `git diff -- <file>`

**Throw away changes** (Basecamp and up)
Throws away the changes you made to the selected files and puts them back to how they were at the last snapshot.  
*Think of it as:* Tearing up today's draft and going back to yesterday's clean copy, but Sherpa keeps the torn-up draft in a drawer, just in case.  
*Changes:* The selected files go back to their last saved version. Your edits to them disappear from the folder.  
*Leaves alone:* Other files are not touched. Saved snapshots are not touched. Files picked for the next snapshot (step 4) keep that picked version.  
*Undo:* Click "Undo last action" straight away. Sherpa saved a backup of your changes before throwing them away.  
*Git:* `git restore --worktree -- <file>`

#### Pick what to save

**Add everything** (Basecamp and up)
Picks every changed, new and deleted file to go into your next snapshot.  
*Think of it as:* Sweeping every loose photo on the desk into the tray at once.  
*Changes:* Every changed file moves to the "ready to save" list.  
*Leaves alone:* No file is changed and no snapshot is saved yet.  
*Undo:* Take files back out one at a time, or all together, with "Take out of the next snapshot".  
*Git:* `git add --all`

**Add to the next snapshot** (Basecamp and up)
Picks this file's changes to go into your next snapshot.  
*Think of it as:* Putting a photo into the tray of pictures you'll glue into the album next. Nothing is glued in yet.  
*Changes:* The file moves to the "ready to save" list.  
*Leaves alone:* The file itself is not changed. No snapshot is saved yet. That happens in step 5.  
*Undo:* Use "Take out of the next snapshot" to put it back. Nothing is lost.  
*Git:* `git add -- <file>`

**Take out of the next snapshot** (Basecamp and up)
Takes this file back out of your next snapshot.  
*Think of it as:* Lifting a photo back out of the tray. You still have the photo, it just won't go in the album this time.  
*Changes:* The file moves back to the "changed, not picked" list.  
*Leaves alone:* Your edits to the file are kept exactly as they are.  
*Undo:* Add it again with "Add to the next snapshot".  
*Git:* `git restore --staged -- <file>`

**Stage selected lines** (Climber and up)
Stage only the selected lines of the diff. With no selection, the whole hunk under the cursor. Builds a partial patch and runs `git apply --cached --recount`.  
*Git:* `git apply --cached --recount -`

**Unstage selected lines** (Climber and up)
Unstage only the selected lines of the staged diff (or the hunk under the cursor). Reverse-applies a partial patch to the index.  
*Git:* `git apply --cached --reverse --recount -`

#### Save a snapshot

**Save snapshot** (Basecamp and up)
Saves the picked changes as a new snapshot in your project's history, with a message describing what you did.  
*Think of it as:* Gluing the photos from the tray into the album and writing a caption under them.  
*Changes:* A new snapshot is added to the current branch. The "ready to save" list becomes empty.  
*Leaves alone:* Your files are not changed. Nothing is sent to the internet. That only happens when you Share (step 6).  
*Undo:* Until you share it, the snapshot can be undone from "Look back & undo" (step 8), and your changes come back as unsaved edits.  
*Git:* `git commit -m <message>`

**Set your name and email** (Basecamp and up)
Tells Git your name and email address, so every snapshot you save is signed with them.  
*Think of it as:* Writing your name on the inside cover of the album, so everyone knows whose captions they are reading.  
*Changes:* Git remembers your name and email for future snapshots.  
*Leaves alone:* No files change and no snapshots change. Nothing is sent anywhere until you share snapshots.  
*Undo:* Change them again here at any time. Snapshots already saved keep the name they were saved with.  

**Fix the last snapshot** (Trekker and up)
Replaces the last [commit](#glossary-commit) with a new one: staged changes are added and the message is replaced. It rewrites history, so only amend snapshots you haven't [pushed](#glossary-push). Sherpa warns you if you have.  
*Git:* `git commit --amend -m <message>`

#### Share & update

**Check for updates** (Basecamp and up)
Checks the online copy of your project for anything new, and downloads it so Sherpa can show you.  
*Think of it as:* Checking the mailbox and reading the envelopes, without opening any or changing anything on your desk.  
*Changes:* Sherpa learns about new snapshots on the server, and may show "behind" counts.  
*Leaves alone:* Your files, your branches and your saved snapshots are all left exactly as they were. This is always safe.  
*Undo:* Nothing to undo.  
*Git:* `git fetch --prune --progress`

**Combine with the online project** (Basecamp and up)
Joins your project with the online project, when the two were started separately (for example, you created the GitHub project with a README file).  
*Think of it as:* Two people each started a scrapbook on the same topic. This binds both into one book, keeping every page from each.  
*Changes:* The online project's files and snapshots are added to yours, joined by one new "combining" snapshot.  
*Leaves alone:* None of your snapshots or files are removed.  
*Undo:* Undo last action moves your project back to how it was before combining.  
*Git:* `git pull --progress --no-rebase --allow-unrelated-histories`

**Connect to an online copy** (Basecamp and up)
Links this project on your computer to an online copy (for example a new, empty project you created on GitHub), so you can share your snapshots there.  
*Think of it as:* Writing the address of the shared library inside your album, so you know where to post new pages.  
*Changes:* Sherpa remembers the online address under the name "origin". Nothing is uploaded yet. That happens when you share.  
*Leaves alone:* Your files and snapshots are not changed.  
*Undo:* Undo last action removes the link again.  
*Git:* `git remote add origin <url>`

**Get updates** (Basecamp and up)
Brings the newest snapshots from the online copy into your branch, so you have everyone's latest work.  
*Think of it as:* Opening the mail and filing the new pages into your notebook in the right places.  
*Changes:* New snapshots are added to your branch, and your files update to include other people's changes.  
*Leaves alone:* Your own saved snapshots are kept. Nothing you have is sent anywhere.  
*Undo:* Look back & undo (step 8) can return your branch to where it was before the pull.  
*Git:* `git pull --progress`

**Publish this branch** (Basecamp and up)
Puts this branch online for the first time and links the two, so future sharing is one click.  
*Think of it as:* Mailing your notebook's first copy to the shared library and asking them to keep it in sync with yours.  
*Changes:* A branch with the same name is created on the server and receives your snapshots.  
*Leaves alone:* Your files and snapshots on this computer stay the same.  
*Undo:* The online branch can be deleted later, but others may already have seen it.  
*Git:* `git push --progress -u origin <branch>`

**Share my snapshots** (Basecamp and up)
Sends your new snapshots to the online copy of the project, so other people (and your other computers) can get them.  
*Think of it as:* Posting your new album pages to everyone who shares the album. Once posted, others may already have copies.  
*Changes:* The online copy gains your new snapshots.  
*Leaves alone:* Your files and your snapshots on this computer stay the same.  
*Undo:* This can't be fully taken back, because others may already have downloaded it. To cancel a change, save a new snapshot that reverses it (Reverse a snapshot, step 8) and share that.  
*Git:* `git push --progress`

**Add remote** (Climber and up)
Add another remote (e.g. `upstream` for the original of a fork).  
*Git:* `git remote add <name> <url>`

**Change remote URL** (Climber and up)
Change a remote's URL, for example switching from HTTPS to SSH, or after a repository moved.  
*Git:* `git remote set-url <name> <url>`

**Remove remote** (Climber and up)
Remove a remote and its remote-tracking branches. Nothing on the server changes. Undo re-adds it with the same URL.  
*Git:* `git remote remove <name>`

**Rename remote** (Climber and up)
Rename a remote. Its remote-tracking branches and upstream settings follow.  
*Git:* `git remote rename <name> <new-name>`

#### Combine work

**Cancel the merge** (Basecamp and up)
Cancels combining and puts every file back exactly as it was before you started.  
*Think of it as:* Deciding not to merge two drafts after all, and putting both back in their folders untouched.  
*Changes:* The half-finished combination is thrown away, including any clashes you've already sorted out.  
*Leaves alone:* Every snapshot you saved before is kept. Nothing online changes.  
*Undo:* Start combining again ("Get updates" or "Bring in another branch").  
*Git:* `git merge --abort`

**Finish combining** (Basecamp and up)
Finishes combining, once every clashing file is marked as fixed, by saving one "combining" snapshot.  
*Think of it as:* Stapling the merged pages together and writing "combined" on the cover.  
*Changes:* A new snapshot is saved that joins both lines of work.  
*Leaves alone:* Nothing is sent online until you share.  
*Undo:* Undo last action takes this snapshot back. The files stay combined but unsaved.  
*Git:* `git merge --continue`

**Keep my version** (Basecamp and up)
Settles this file by keeping your version and dropping the other side's changes to it.  
*Think of it as:* Two people edited the same paragraph. You keep your wording and set theirs aside.  
*Changes:* The file becomes your version and is marked as fixed.  
*Leaves alone:* Other files are not touched. The other side's changes to other files are still combined in.  
*Undo:* Undo last action brings the clash back, so you can choose again.  
*Git:* `git checkout --ours -- <file>`

**Keep their version** (Basecamp and up)
Settles this file by taking the other side's version and dropping your changes to it.  
*Think of it as:* Two people edited the same paragraph. You accept their wording instead of yours.  
*Changes:* The file becomes their version and is marked as fixed.  
*Leaves alone:* Other files are not touched. Your changes to other files are kept.  
*Undo:* Undo last action brings the clash back, so you can choose again.  
*Git:* `git checkout --theirs -- <file>`

**Mark as fixed** (Basecamp and up)
Tells Sherpa you've finished sorting out this file by hand. Make sure no <<<<<<< or >>>>>>> marker lines are left.  
*Think of it as:* Ticking a paragraph off as "agreed" after rewriting it to include both people's ideas.  
*Changes:* The file is marked as fixed, with the content you wrote.  
*Leaves alone:* Your edit is saved exactly as you wrote it.  
*Undo:* Undo last action brings the clash markers back.  
*Git:* `git add -- <file>`

**Bring in another branch** (Trekker and up)
Brings another [branch](#glossary-branch)'s snapshots into the current one. If both changed the same lines, Git stops with a [conflict](#glossary-conflict) and Sherpa guides you through it.  
*Git:* `git merge --no-edit <branch>`

**Abort rebase** (Climber and up)
Stop the rebase and return the branch exactly to where it was before it started.  
*Git:* `git rebase --abort`

**Cancel copying** (Climber and up)
Cancel the cherry-pick and restore the previous state.  
*Git:* `git cherry-pick --abort`

**Continue rebase** (Climber and up)
After resolving the current commit's conflicts (all staged), continue replaying the remaining commits.  
*Git:* `git rebase --continue`

**Finish copying** (Climber and up)
After resolving conflicts, create the cherry-picked commit.  
*Git:* `git cherry-pick --continue`

**Rebase onto** (Climber and up)
Replay this branch's commits on top of the chosen branch, for a straight history. Rewrites the commits (new IDs): don't rebase commits others already have. Conflicts open the resolver. Note that during a rebase "yours" is the commit being replayed.  
*Git:* `git rebase <branch>`

**Skip this snapshot** (Climber and up)
Drop the commit currently being replayed and continue with the rest. Its changes are discarded from the rebased branch.  
*Git:* `git rebase --skip`

#### Look back & undo

**Cancel reversing** (Basecamp and up)
Cancels reversing a snapshot that ran into clashing changes, and puts everything back as it was.  
*Think of it as:* Deciding not to erase that page after all, and smoothing it back down.  
*Changes:* The half-finished reversal is cancelled. Files go back to how they were before you started.  
*Leaves alone:* Your saved snapshots are not touched.  
*Undo:* Start the reversal again from "Look back & undo".  
*Git:* `git revert --abort`

**Finish reversing** (Basecamp and up)
Finishes reversing an old snapshot, once every clashing file is marked as fixed.  
*Think of it as:* Finishing the corrections and filing the corrected page.  
*Changes:* A new snapshot is saved that reverses the old one.  
*Leaves alone:* The old snapshot stays in history. Nothing is sent online.  
*Undo:* Undo last action takes the new snapshot back.  
*Git:* `git revert --continue`

**Look inside a snapshot** (Basecamp and up)
Opens one snapshot so you can see its message, who made it, when, and exactly what it changed.  
*Think of it as:* Taking one page out of the album to look at it closely.  
*Changes:* Nothing. This only shows you information.  
*Leaves alone:* Everything stays exactly as it is.  
*Undo:* Nothing to undo.  
*Git:* `git show --stat --patch <commit>`

**Show history** (Basecamp and up)
Shows the list of every snapshot saved in this project, newest first.  
*Think of it as:* Flipping back through the album, page by page, reading each caption.  
*Changes:* Nothing. This only shows you information.  
*Leaves alone:* Everything stays exactly as it is.  
*Undo:* Nothing to undo.  
*Git:* `git log --oneline --graph --decorate --max-count=500`

**Reverse a snapshot** (Trekker and up)
Makes a new [commit](#glossary-commit) that undoes the changes of the selected one. History isn't rewritten, so it is safe even for snapshots you've already [pushed](#glossary-push).  
*Git:* `git revert --no-edit <commit>`

**Copy this snapshot here** (Climber and up)
Apply the selected commit's changes onto the current branch as a new commit. Conflicts open the resolver.  
*Git:* `git cherry-pick <commit>`

**Move branch here (discard changes)** (Climber and up)
Move the current branch to the selected commit and make the files match it. Uncommitted changes are discarded (Sherpa backs them up first). Later commits stay reachable through the reflog.  
*Git:* `git reset --hard <commit>`

**Move branch here (keep changes, unstaged)** (Climber and up)
Move the current branch to the selected commit. Changes from the later commits stay in your files, unstaged. Rewrites history.  
*Git:* `git reset --mixed <commit>`

**Move branch here (keep everything staged)** (Climber and up)
Move the current branch to the selected commit. The commits after it disappear from the branch, but all their changes stay staged. Rewrites history: avoid once pushed.  
*Git:* `git reset --soft <commit>`

**Rewrite history after this…** (Summit and up)
Interactive rebase of the commits after the selected one: reorder, reword, squash, fixup or drop. Sherpa writes the todo list (GIT_SEQUENCE_EDITOR). Reword becomes pick + exec commit --amend.  
*Git:* `git rebase -i <commit>`

#### Advanced drawer

**Bring back (keep copy)** (Trekker and up)
Brings a [stashed](#glossary-stash) set of changes back into your files and keeps a copy on the shelf, in case you need it again.  
*Git:* `git stash apply 'stash@{0}'`

**Bring back (remove copy)** (Trekker and up)
Brings a [stashed](#glossary-stash) set of changes back into your files and removes it from the shelf. If it causes a [conflict](#glossary-conflict), the shelf copy is kept.  
*Git:* `git stash pop 'stash@{0}'`

**Delete put-aside changes** (Trekker and up)
Deletes a [stash](#glossary-stash) entry permanently. Sherpa saves a [backup](#glossary-safety-ref) first, so Undo last action can bring it back.  
*Git:* `git stash drop 'stash@{0}'`

**Label this snapshot** (Trekker and up)
Puts a permanent label, such as `v1.0`, on the current [commit](#glossary-commit), with a message. Tags are not shared until you push them.  
*Git:* `git tag -a <tag> -m <message>`

**List put-aside changes** (Trekker and up)
Shows everything on the [stash](#glossary-stash) shelf, newest first, with the note you gave each one.  
*Git:* `git stash list`

**Put changes aside** (Trekker and up)
Puts your uncommitted changes, new files included, on a shelf (a [stash](#glossary-stash)) and gives you a clean folder. Handy before switching branches or pulling.  
*Git:* `git stash push --include-untracked -m <note>`

**Remove a label** (Trekker and up)
Removes a [tag](#glossary-tag) from your computer. If it was already pushed, it stays on the [remote](#glossary-remote) until deleted there too.  
*Git:* `git tag -d <tag>`

**Share a label** (Trekker and up)
Sends a [tag](#glossary-tag) to the [remote](#glossary-remote), so others see the label too. Other people may rely on a shared tag, so don't move or delete it afterwards.  
*Git:* `git push origin tag <tag>`

**Create a branch here** (Climber and up)
Create a branch at the selected reflog entry. The safe way to recover "lost" commits after a reset, rebase or deleted branch.  
*Git:* `git branch <branch> <commit>`

**Remove setting** (Climber and up)
Remove a git config value from the chosen scope.  
*Git:* `git config --local --unset <key>`

**Save .gitignore** (Climber and up)
Write the edited `.gitignore`. Already-tracked files stay tracked until you `git rm --cached` them.  

**Set setting** (Climber and up)
Set a git config value in this repository (--local) or for your user (--global).  
*Git:* `git config --local <key> <value>`

**Add submodule** (Summit and up)
Add another repository as a submodule at the given path (records URL and commit in .gitmodules).  
*Git:* `git submodule add <url> <folder>`

**Add worktree** (Summit and up)
Check out a branch into an additional folder that shares this repository. Work on two branches at once without stashing.  
*Git:* `git worktree add <folder> <branch>`

**Bad** (Summit and up)
Mark the checked-out commit as bad (the problem is present).  
*Git:* `git bisect bad`

**End bisect** (Summit and up)
End the bisect and return to the branch you started from.  
*Git:* `git bisect reset`

**Good** (Summit and up)
Mark the checked-out commit as good (the problem is absent).  
*Git:* `git bisect good`

**Remove worktree** (Summit and up)
Remove a linked worktree folder. git refuses if it has uncommitted changes.  
*Git:* `git worktree remove <folder>`

**Run command** (Summit and up)
Run any git command in this repository (type it without the leading `git`). Output goes to the command log. It can't be undone automatically: the reflog is your safety net.  
*Git:* `git <command>`

**Skip** (Summit and up)
This commit can't be tested (e.g. doesn't build). Pick a nearby one.  
*Git:* `git bisect skip`

**Start bisect** (Summit and up)
Binary-search history for the commit that introduced a problem: give a known-bad commit (default HEAD) and a known-good one, then mark each checked-out commit Good or Bad.  
*Git:* `git bisect start HEAD <commit>`

**Update submodules** (Summit and up)
Initialise and update all submodules, recursively, to the commits recorded in this repository.  
*Git:* `git submodule update --init --recursive --progress`


<!-- END GENERATED: action-help -->

## 29. Glossary

<!-- BEGIN GENERATED: glossary -->

<a id="glossary-branch"></a>**Branch**: A separate line of work, so you can try things without disturbing the main version. A branch is a named timeline of [snapshots](#glossary-commit). The main one is usually called `main`. You start a new branch to work on a feature or fix. When it is ready, you [merge](#glossary-merge) it back. Creating a branch is instant and costs nothing: it is just a label pointing at a commit.

<a id="glossary-clone"></a>**Clone**: Download a complete copy of a repository, history included. Cloning copies every file and every [snapshot](#glossary-commit) from a [remote](#glossary-remote) to your computer, and remembers where it came from so you can [pull](#glossary-pull) updates and [push](#glossary-push) your own work later.

<a id="glossary-commit"></a>**Commit**: A saved snapshot of your project, with a note saying what changed. A commit is a photo of all your files at one moment, plus a short message, your name, and the time. Commits are linked one after another into a timeline, so you can always go back and see, or restore, any earlier state. Each commit has a unique ID called a [hash](#glossary-hash).

<a id="glossary-conflict"></a>**Conflict**: Two sets of changes to the same lines that Git can't combine on its own. A conflict happens during a [merge](#glossary-merge), [pull](#glossary-pull) or [rebase](#glossary-rebase) when the same part of a file was changed differently on both sides. Git marks the spot and waits for you to decide: keep yours, keep theirs, or write a combination. Nothing is lost while you decide.

<a id="glossary-diff"></a>**Diff**: A side-by-side view of what changed: lines removed and lines added. A diff compares two versions of a file. Removed lines are usually shown in red with a minus sign, added lines in green with a plus sign. Changed lines show up as one removed plus one added.

<a id="glossary-fetch"></a>**Fetch**: Check the remote for new snapshots, without changing your files. Fetch downloads new [snapshots](#glossary-commit) and branches from the [remote](#glossary-remote) and shows you what is new. Your own files and branches are not touched. It is always safe.

<a id="glossary-hash"></a>**Hash**: The unique ID of a commit, such as `3f9a2c1`. Git names every [commit](#glossary-commit) with a long code made of letters and numbers, worked out from its contents. Usually the first seven characters are enough to identify it. If two commits have the same hash, they are the same commit.

<a id="glossary-head"></a>**Head**: Where you are right now: the branch and snapshot your files come from. `HEAD` is Git's name for "the current position". Normally it points at a [branch](#glossary-branch), and new [snapshots](#glossary-commit) are added to that branch. If HEAD points straight at an old commit instead (a "detached HEAD"), new snapshots don't belong to any branch until you create one.

<a id="glossary-merge"></a>**Merge**: Combine another branch's work into the current branch. Merging takes the [snapshots](#glossary-commit) from another [branch](#glossary-branch) and joins them into yours. Usually Git does this automatically. If both branches changed the same lines, Git asks you to choose. That is a [conflict](#glossary-conflict).

<a id="glossary-pull"></a>**Pull**: Bring the remote's new snapshots into your branch. Pull is [fetch](#glossary-fetch) followed by combining the downloaded work into your current [branch](#glossary-branch) (by [merge](#glossary-merge) or [rebase](#glossary-rebase), depending on your settings). If you and someone else changed the same lines, you may get a [conflict](#glossary-conflict) to resolve.

<a id="glossary-push"></a>**Push**: Send your new snapshots to the remote, so others can see them. Push uploads the [snapshots](#glossary-commit) on your branch that the [remote](#glossary-remote) doesn't have yet. Once pushed, other people may download them, so a push is hard to take back. Instead of deleting, you make a new commit that reverses it (see [revert](#glossary-revert)).

<a id="glossary-rebase"></a>**Rebase**: Replay your snapshots on top of another branch, as if you had started from there. Rebase moves your [snapshots](#glossary-commit) so they sit on top of the latest version of another [branch](#glossary-branch). The result is a straight, tidy history. It rewrites your snapshots (they get new [IDs](#glossary-hash)), so don't rebase snapshots you have already [pushed](#glossary-push) and shared.

<a id="glossary-remote"></a>**Remote**: A copy of the repository on another computer, usually a server like GitHub. A remote is another copy of your [repository](#glossary-repository) that you exchange work with. The one you cloned from is called `origin` by default. You [push](#glossary-push) to send your snapshots there and [pull](#glossary-pull) to bring others' snapshots back.

<a id="glossary-repository"></a>**Repository**: A project folder that remembers its whole history. A repository (or "repo") is an ordinary folder with a hidden `.git` folder inside it. The hidden folder holds every [snapshot](#glossary-commit) ever saved, every [branch](#glossary-branch), and the settings. Delete the `.git` folder and the files stay, but the history is gone.

<a id="glossary-revert"></a>**Revert**: Undo an old snapshot by adding a new one that does the opposite. Revert doesn't delete history. It creates a new [commit](#glossary-commit) that reverses the changes of an earlier one. That makes it safe even for snapshots you have already [pushed](#glossary-push).

<a id="glossary-safety-ref"></a>**Safety-ref**: A hidden backup Sherpa makes before anything destructive. Before an action that can lose work, Sherpa saves the current state under `refs/gitsherpa/backup/…`. These backups stay on your computer, are never pushed, and are cleaned up after 30 days. "Undo last action" uses them.

<a id="glossary-staging"></a>**Staging**: The "next snapshot" tray: changes you have picked to go into the next commit. Git doesn't save every change automatically. You first pick which changes go into the next [snapshot](#glossary-commit). This picking area is called the staging area, or the index. It lets you save related changes together and leave unfinished work out. Staging is easy to undo.

<a id="glossary-stash"></a>**Stash**: A shelf to put unfinished changes aside, so you can come back to them later. Stashing takes your uncommitted changes, saves them on a shelf, and gives you a clean [working-tree](#glossary-working-tree). Later you bring them back with apply (keeps a copy on the shelf) or pop (removes it from the shelf).

<a id="glossary-tag"></a>**Tag**: A permanent label on a snapshot, such as `v1.0`. A tag marks an important [commit](#glossary-commit), typically a release. Unlike a [branch](#glossary-branch), a tag doesn't move when new snapshots are added. Tags have to be [pushed](#glossary-push) separately to share them.

<a id="glossary-upstream"></a>**Upstream**: The remote branch your local branch is paired with. When your branch has an upstream, for example `origin/main`, Sherpa can tell you how many snapshots you are ahead (not yet pushed) or behind (not yet pulled), and push and pull know where to go.

<a id="glossary-working-tree"></a>**Working-tree**: The files you actually see and edit in the project folder. The working tree is your project as it is on disk right now, including changes you haven't saved into a [snapshot](#glossary-commit) yet. Git compares it with the last snapshot to show you what changed.

<!-- END GENERATED: glossary -->

## 30. Files, settings, privacy and uninstalling

**Your preferences** (level, recent projects, "don't ask again" choices, window layout) are stored with Qt's standard settings:

| System | Location |
|---|---|
| Linux | `~/.config/TCTech/gitsherpa.conf` |
| Windows | registry key `HKEY_CURRENT_USER\Software\TCTech\gitsherpa` |
| macOS | `~/Library/Preferences/com.tctech.gitsherpa.plist` |

**Sherpa's data folder** holds the sign-in helper script and the practice project:

| System | Location |
|---|---|
| Linux | `~/.local/share/TCTech/gitsherpa/` |
| Windows | `%APPDATA%\TCTech\gitsherpa\` |
| macOS | `~/Library/Application Support/TCTech/gitsherpa/` |

**Inside each repository**, Sherpa keeps backups under `refs/gitsherpa/backup/` and, before a project's first snapshot only, in `.git/gitsherpa/backup/`. Both stay inside the hidden `.git` folder, are never shared, and are pruned after 30 days.

**Your name and email** are stored in Git's own configuration (`~/.gitconfig`, or `.git/config` for one project), not by Sherpa.

**Privacy.** Sherpa for Git has no telemetry, no accounts and no update checks. It never stores passwords or tokens. It makes no network connections of its own: Git connects when you clone, check for updates, get updates or share. **Help ▸ User Guide** opens this guide in your web browser.

**Uninstalling.** Windows: delete the folder you unzipped, and the data folder above if you want. Linux: delete `~/.local/bin/gitsherpa`, `~/.local/share/applications/gitsherpa.desktop`, `~/.local/share/icons/hicolor/256x256/apps/gitsherpa.png` and the data and settings files above. From source: delete the folder. Your repositories are untouched: they are ordinary Git repositories and keep working with any Git tool.

**Licence.** Sherpa for Git is free software under the GNU General Public License, version 3. Source code, issue tracker and releases: <https://github.com/rajivtctech/GitSherpa>.
