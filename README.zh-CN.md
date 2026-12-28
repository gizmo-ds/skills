# skills

[English](./README.md) | 简体中文

面向 AI 编程助手（Claude Code、Codex、Antigravity、Cursor 等兼容 `SKILL.md` 规范的 Agent）的个人可复用技能合集。

## 可用技能

| 技能 | 平台 | 说明 |
| --- | --- | --- |
| [`linux-headless-gui`](./skills/linux-headless-gui/SKILL.md) | Linux | 在纯离屏虚拟显示环境中启动、交互测试并截取 Linux GUI 应用与游戏画面——不弹窗、不抢焦点、不播放声音。按场景自动选择双后端：**wlroots headless**（`labwc`/`cage`/`sway` + `grim` + 零依赖 `wlrctl.py`）覆盖原生 Wayland/XWayland/GTK/Qt/Electron/OpenGL/Vulkan 桌面应用与 Minecraft 客户端 GUI，**gamescope headless**（`gamescope --backend headless` + `xctl`）覆盖需要锁定鼠标的游戏操作与全屏 3D 游戏。 |

## 安装方式

### 使用 `skills` CLI

```bash
# 交互式浏览并安装本仓库中的技能
npx skills add gizmo-ds/skills

# 直接安装指定技能（追加 -g 可安装到全局）
npx skills add gizmo-ds/skills --skill linux-headless-gui
```

### 手动安装

克隆本仓库后，将 `skills/<skill-name>` 目录复制或软链接到你的 Agent 技能目录（例如 `~/.agents/skills/`、`~/.claude/skills/`，或项目内的 `.agents/skills/`）。

> **`linux-headless-gui` 环境要求：**
> - **wlroots 后端（桌面 GUI 与 Minecraft GUI 默认首选）：** 需要支持 headless 后端的 wlroots 合成器（桌面应用推荐 `labwc`，Minecraft 使用 `cage`，也支持 `sway`）、`grim` 和 `python3`。内置 `wlrctl.py` 仅依赖 Python 标准库，无需编译。
> - **gamescope 后端（锁定鼠标的游戏操作与全屏 3D 游戏）：** 需要 `gamescope`、`gcc` 及 X11/XTest 开发库（`libX11`、`libXtst`）。使用时会自动将内置的 `xctl.c` 编译至隔离临时目录。

## 目录结构

```text
skills/
└── <skill-name>/
    ├── SKILL.md      # 技能元数据（name、description）与路由/主流程说明
    ├── references/   # 按需加载的后端详细文档（可选）
    └── scripts/      # 技能附带的辅助脚本或工具源码（可选）
```

## 开源协议

[MIT](./LICENSE) © Gizmo
