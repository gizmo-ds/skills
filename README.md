# skills

English | [简体中文](./README.zh-CN.md)

Personal collection of reusable skills for AI coding agents (Claude Code, Codex, Antigravity, Cursor, and other `SKILL.md`-compatible agents).

## Available Skills

| Skill | Platform | Description |
| --- | --- | --- |
| [`gamescope-headless-screenshot`](./skills/gamescope-headless-screenshot/SKILL.md) | Linux | Launch Minecraft clients (Fabric, NeoForge, Forge, Stonecutter, Architectury) or other OpenGL/Vulkan GUI apps offscreen via `gamescope --backend headless`, drive input with a bundled X11 XTest helper (`xctl`), and capture screenshots without opening windows, stealing focus, or playing audio. |

## Installation

### Via `skills` CLI

```bash
# Browse and install skills from this repository
npx skills add gizmo-ds/skills

# Install a specific skill directly (append -g for global installation)
npx skills add gizmo-ds/skills --skill gamescope-headless-screenshot
```

### Manual Installation

Clone this repository and copy or symlink the desired skill folder under `skills/<skill-name>` into your agent's skills directory (e.g., `~/.agents/skills/`, `~/.claude/skills/`, or `.agents/skills/` in your project).

> **Note for `gamescope-headless-screenshot`:** Requires Linux with `gamescope`, `gcc`, and X11/XTest development headers (`libX11`, `libXtst`). The input helper `xctl.c` is compiled automatically into an isolated temporary runtime directory when the skill runs.

## Repository Layout

```text
skills/
└── <skill-name>/
    ├── SKILL.md      # Skill metadata (name, description) and workflow instructions
    └── scripts/      # Optional helper scripts and tools bundled with the skill
```

## License

[MIT](./LICENSE) © Gizmo
