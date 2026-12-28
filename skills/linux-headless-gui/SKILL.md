---
name: linux-headless-gui
description: >-
  Launch, interact with, test, and capture screenshots of Linux GUI apps and
  games completely offscreen—no host window popups, no focus stealing, and no
  audio output. Automatically selects between two GPU-accelerated backends:
  wlroots headless (labwc/cage/sway + grim + wlrctl.py) for native Wayland,
  XWayland, GTK, Qt, Electron, OpenGL, and Vulkan desktop apps and Minecraft
  client GUIs (Fabric, NeoForge, Forge, Stonecutter, Architectury), or gamescope
  headless (gamescope --backend headless + xctl) for pointer-locked gameplay and
  fullscreen 3D games. Use when asked to launch a Linux GUI app or game to verify
  UI, drive interactions, or capture screenshots non-intrusively.
---

# Linux Headless Offscreen GUI Testing & Screenshots

Run GPU-accelerated Linux GUI apps and games completely offscreen: no desktop
windows, no focus stealing, and no audio output.

## Step 1 — Choose Backend

Inspect what the target app is and which tools are installed:

```bash
for cmd in labwc cage sway grim python3 gamescope gcc; do
  printf '%-10s %s\n' "$cmd" "$(command -v "$cmd" 2>/dev/null || echo missing)"
done
```

| Target Workload | Backend | Load Reference |
| --- | --- | --- |
| Desktop GUI apps (GTK, Qt, Electron, native Wayland, XWayland, multi-window, dialogs/menus, OpenGL/Vulkan apps without a built-in screenshot key) | **wlroots headless** (`labwc` / `cage` / `sway` + `grim` + `wlrctl.py`) — **default** | [references/wlroots.md](./references/wlroots.md) |
| Minecraft client GUIs: title screen, menus, mod config and other screens (Fabric, NeoForge, Forge, Stonecutter, Architectury) | **wlroots headless** with `cage` | [references/wlroots.md](./references/wlroots.md#minecraft-clients-cage) |
| Pointer-locked gameplay (e.g., turning the camera in a Minecraft world) or fullscreen 3D games needing gamescope resolution emulation | **gamescope headless** (`gamescope --backend headless` + `xctl`) | [references/gamescope.md](./references/gamescope.md) |

Read **only** the selected backend reference file before launching anything.

- If neither backend's required tools are installed, **stop and ask the user**
  before falling back to any visible host window.
- If the preferred backend for a workload is missing, the other backend may work
  as a fallback (for example, `gamescope` can run Minecraft GUIs, or single-window
  OpenGL/Vulkan apps if they have a built-in screenshot shortcut).

## Shared Rules (Both Backends)

1. **Strict display isolation**: Always create a private `XDG_RUNTIME_DIR`
   (`mktemp -d`) and unset host `WAYLAND_DISPLAY` (and `DISPLAY` for wlroots)
   so nothing ever attaches to or steals focus from the user's host desktop.
2. **Always mute audio**: Pass `ALSOFT_DRIVERS=null`, `SDL_AUDIODRIVER=dummy`,
   `PULSE_SERVER=/nonexistent`, and `PIPEWIRE_REMOTE=/nonexistent`.
3. **Visual verification**: Take a reference screenshot before clicking by
   coordinates; always inspect finalized PNGs with your image reading tool to
   verify layout, text, and state transitions.
4. **Preserve finalized screenshots**: Save requested screenshots to the user's
   path, or to a separate `mktemp -d` output folder kept after temporary runtime
   cleanup, and report their full paths.
5. **Clean exit & restore state**: Terminate test apps and the headless
   compositor cleanly, verify no lingering processes remain (`pgrep`), restore
   any temporarily edited project/run configs (e.g., Minecraft `options.txt`),
   and remove the temporary runtime directory.
