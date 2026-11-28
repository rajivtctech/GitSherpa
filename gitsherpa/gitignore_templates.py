"""Starter .gitignore blocks (SPEC F-26). Short and conservative: easy to read and extend."""

TEMPLATES: dict[str, str] = {
    "Python": "__pycache__/\n*.py[cod]\n*.egg-info/\n.venv/\nvenv/\nbuild/\ndist/\n.pytest_cache/\n.mypy_cache/\n",
    "Node / JavaScript": "node_modules/\nnpm-debug.log*\nyarn-error.log*\ndist/\nbuild/\n.env\n",
    "Java / Gradle / Maven": "*.class\n*.jar\nbuild/\n.gradle/\ntarget/\n",
    "C / C++ / CMake": "*.o\n*.obj\n*.a\n*.so\n*.dll\n*.exe\nbuild/\nCMakeFiles/\nCMakeCache.txt\n",
    "Arduino / PlatformIO": ".pio/\nbuild/\n*.elf\n*.hex\n*.bin\n*.uf2\n.vscode/.browse*\n",
    "KiCad": "*-backups/\n*.kicad_prl\nfp-info-cache\n_autosave-*\n*.lck\n\\#auto_saved_files\\#\n",
    "LaTeX": "*.aux\n*.log\n*.out\n*.toc\n*.synctex.gz\n*.fls\n*.fdb_latexmk\n*.bbl\n*.blg\n",
    "macOS": ".DS_Store\n._*\n.Spotlight-V100\n.Trashes\n",
    "Windows": "Thumbs.db\nDesktop.ini\n$RECYCLE.BIN/\n",
    "Linux": "*~\n.directory\n.Trash-*\n",
    "VS Code": ".vscode/*\n!.vscode/settings.json\n!.vscode/extensions.json\n",
    "JetBrains IDEs": ".idea/\n*.iml\n",
    "Secrets (recommended)": ".env\n.env.*\n*.pem\n*.key\nsecrets.*\ncredentials.json\n",
}


def append_template(current: str, name: str) -> str:
    """`current` with the named block added once, under a comment header."""
    block = TEMPLATES[name]
    header = f"# --- {name} ---"
    if header in current:
        return current
    sep = "" if not current or current.endswith("\n\n") else ("\n" if current.endswith("\n") else "\n\n")
    return f"{current}{sep}{header}\n{block}"
