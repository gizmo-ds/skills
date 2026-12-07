# skills

[English](./README.md) | 简体中文

面向 AI 编程助手（Claude Code、Codex、Antigravity、Cursor 等兼容 `SKILL.md` 规范的 Agent）的个人可复用技能合集。

## 可用技能

| 技能 | 平台 | 说明 |
| --- | --- | --- |
| [`gamescope-headless-screenshot`](./skills/gamescope-headless-screenshot/SKILL.md) | Linux | 通过 `gamescope --backend headless` 在纯离屏虚拟显示环境中启动 Minecraft 客户端（Fabric、NeoForge、Forge、Stonecutter、Architectury）或其他 OpenGL/Vulkan GUI 应用，借助内置的 X11 XTest 辅助工具（`xctl`）驱动键鼠交互并截取高清画面——不弹窗、不抢焦点、不播放声音。 |

## 安装方式

### 使用 `skills` CLI

```bash
# 交互式浏览并安装本仓库中的技能
npx skills add gizmo-ds/skills

# 直接安装指定技能（追加 -g 可安装到全局）
npx skills add gizmo-ds/skills --skill gamescope-headless-screenshot
```

### 手动安装

克隆本仓库后，将 `skills/<skill-name>` 目录复制或软链接到你的 Agent 技能目录（例如 `~/.agents/skills/`、`~/.claude/skills/`，或项目内的 `.agents/skills/`）。

> **`gamescope-headless-screenshot` 环境要求：** 需要 Linux 环境，并已安装 `gamescope`、`gcc` 及 X11/XTest 开发库（`libX11`、`libXtst`）。技能运行时会自动将输入辅助工具 `xctl.c` 编译至隔离的临时运行时目录。

## 目录结构

```text
skills/
└── <skill-name>/
    ├── SKILL.md      # 技能元数据（name、description）与操作步骤说明
    └── scripts/      # 技能附带的辅助脚本或工具源码（可选）
```

## 开源协议

[MIT](./LICENSE) © Gizmo
