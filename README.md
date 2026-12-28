# skills

English | [简体中文](./README.zh-CN.md)

Personal collection of reusable skills for AI coding agents (Claude Code, Codex, Antigravity, Cursor, and other `SKILL.md`-compatible agents).

## Available Skills

| Skill | Platform | Description |
| --- | --- | --- |
| [`linux-headless-gui`](./skills/linux-headless-gui/SKILL.md) | Linux | Launch, interact with, test, and capture screenshots of Linux GUI apps and games completely offscreen—no window popups, no focus stealing, and no audio. Automatically selects between **wlroots headless** (`labwc`/`cage`/`sway` + `grim` + zero-dependency `wlrctl.py`) for desktop GUI apps (Wayland/XWayland/GTK/Qt/Electron/OpenGL/Vulkan) and Minecraft client GUIs, and **gamescope headless** (`gamescope --backend headless` + `xctl`) for pointer-locked gameplay and fullscreen 3D games. |

## Installation

### Via `skills` CLI

```bash
# Browse and install skills from this repository
npx skills add gizmo-ds/skills

# Install a specific skill directly (append -g for global installation)
npx skills add gizmo-ds/skills --skill linux-headless-gui
```

### Manual Installation

Clone this repository and copy or symlink the desired skill folder under `skills/<skill-name>` into your agent's skills directory (e.g., `~/.agents/skills/`, `~/.claude/skills/`, or `.agents/skills/` in your project).

> **Requirements for `linux-headless-gui`:**
> - **wlroots backend (default for desktop GUI apps and Minecraft GUIs):** Linux with a headless-capable wlroots compositor (`labwc` recommended for desktop apps, `cage` for Minecraft; `sway` also works), `grim`, and `python3`. The bundled `wlrctl.py` helper uses only the Python standard library.
> - **gamescope backend (pointer-locked gameplay & fullscreen 3D games):** Linux with `gamescope`, `gcc`, and X11/XTest development headers (`libX11`, `libXtst`). The bundled `xctl.c` helper is compiled automatically into an isolated temporary runtime directory when used.

## Repository Layout

```text
skills/
└── <skill-name>/
    ├── SKILL.md      # Skill metadata (name, description) and routing/workflow instructions
    ├── references/   # Optional backend-specific reference docs loaded on demand
    └── scripts/      # Optional helper scripts and tools bundled with the skill
```

## License

[MIT](./LICENSE) © Gizmo
