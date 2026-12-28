# gamescope Headless Backend (`gamescope --backend headless` + `xctl`)

Backend for pointer-locked gameplay (such as moving around a Minecraft world) and
fullscreen OpenGL/Vulkan 3D games that benefit from gamescope's fullscreen
resolution emulation and pointer handling. For Minecraft menus and mod screens,
prefer [`cage`](./wlroots.md#minecraft-clients-cage): it exits cleanly and
returns the game's exit code.

## Prerequisites

```bash
command -v gamescope gcc
```

[../scripts/xctl.c](../scripts/xctl.c) requires X11 + XTest development
libraries (`libX11`, `libXtst`).

## Step 1 — Discover Project Run Command & Directories

Do not hardcode project paths. Inspect the workspace first:

- **Minecraft (Gradle)**:
  - Check `settings.gradle` / `settings.gradle.kts` / `stonecutter.gradle.kts` to
    find the exact client task (e.g., `./gradlew runClient`,
    `./gradlew :fabric:runClient`, or `./gradlew :<version>-<loader>:runClient`).
  - Locate the client run directory (commonly `run/`, `runs/client/`, or
    `versions/<ver>/run/`) containing `options.txt` and `screenshots/`.
- **Other Linux Games / Apps**:
  - Identify the launch command and whether the app has a built-in screenshot
    hotkey (strongly preferred over X11 root-window grabs under `gamescope`).

## Step 2 — Prepare Isolated Runtime & Display Options

1. Create a private `XDG_RUNTIME_DIR` so `gamescope` never attaches to the
   user's host Wayland compositor:

   ```bash
   GS_RUN_DIR=$(mktemp -d /tmp/gs-runtime.XXXXXX)
   chmod 700 "$GS_RUN_DIR"
   ```

2. **Minecraft full-resolution capture (optional)**:
   - For exact `1920x1080` (or target `WxH`) fullscreen screenshots, back up
     `<runDir>/options.txt` and temporarily switch `fullscreen:false` to
     `fullscreen:true`:

     ```bash
     cp "<runDir>/options.txt" "$GS_RUN_DIR/options.txt.bak"
     sed -i 's/^fullscreen:false$/fullscreen:true/' "<runDir>/options.txt"
     ```

   - Always restore `<runDir>/options.txt` from the backup during cleanup.

## Step 3 — Launch Headlessly & Muted

Start the target inside `gamescope --backend headless` as a background task,
unsetting `WAYLAND_DISPLAY` and muting audio drivers:

```bash
env -u WAYLAND_DISPLAY \
  XDG_RUNTIME_DIR="$GS_RUN_DIR" \
  ALSOFT_DRIVERS=null \
  SDL_AUDIODRIVER=dummy \
  PULSE_SERVER=/nonexistent \
  PIPEWIRE_REMOTE=/nonexistent \
  gamescope --backend headless -W 1920 -H 1080 -w 1920 -h 1080 -f -- \
  <launch-command> > "$GS_RUN_DIR/gamescope.log" 2>&1
```

Notes:
- `-W`/`-H` sets the virtual output size; `-w`/`-h` sets the nested game size;
  `-f` requests fullscreen inside the virtual compositor.
- `ALSOFT_DRIVERS=null` forces OpenAL (used by Minecraft) onto `No Output`.
- `SDL_AUDIODRIVER=dummy` mutes SDL-based apps.

## Step 4 — Verify Startup & Read Virtual `DISPLAY`

Inspect `"$GS_RUN_DIR/gamescope.log"` until both the virtual X server and the
application are ready:

```bash
grep -E "Starting Xwayland on|OpenAL initialized|Stopping|Failed to connect" "$GS_RUN_DIR/gamescope.log"
```

Confirm:
1. **Virtual display**: extract `:<N>` from `Starting Xwayland on :<N>` (often
   `:1`; never assume it without checking).
2. **Audio muted** (Minecraft): log shows `OpenAL initialized on device No Output`.
3. **App ready**: wait until the title screen / main window finishes loading
   (e.g., sound engine & resource reload finished in the log).

## Step 5 — Build & Use the X11 XTest Input Helper

Compile [../scripts/xctl.c](../scripts/xctl.c) using
[../scripts/build-xctl.sh](../scripts/build-xctl.sh):

```bash
XCTL=$(bash "<skill-dir>/scripts/build-xctl.sh" "$GS_RUN_DIR/xctl")
```

Send input strictly to the virtual `DISPLAY` discovered in Step 4:

```bash
DISPLAY=:<N> "$XCTL" move 960 540
DISPLAY=:<N> "$XCTL" click 960 540
DISPLAY=:<N> "$XCTL" rclick 960 540
DISPLAY=:<N> "$XCTL" scroll down 3
DISPLAY=:<N> "$XCTL" key Tab
DISPLAY=:<N> "$XCTL" key Return
DISPLAY=:<N> "$XCTL" key Escape
DISPLAY=:<N> "$XCTL" key Ctrl+a
DISPLAY=:<N> "$XCTL" type "en_US"
```

Tips:
- Prefer keyboard navigation (`Tab`, `Shift+Tab`, `Return`, `Escape`, arrow
  keys) when possible, or take a reference screenshot first to read exact pixel
  coordinates for the current `guiScale`.
- Wait ~0.5–1.0s after screen transitions before sending the next input or
  capturing.

## Step 6 — Capture & Inspect Screenshots

Save finalized screenshots to the user's requested path. If no path was given,
create a separate output directory with `mktemp -d /tmp/gs-screenshots.XXXXXX`,
copy finalized screenshots there, and share their full paths with the user.
Keep this directory after cleaning up `GS_RUN_DIR`.

### Minecraft (Preferred: Native `F2`)

Send `F2` to trigger Minecraft's own framebuffer screenshot:

```bash
DISPLAY=:<N> "$XCTL" key F2
```

- Native `F2` writes crisp, exact-resolution PNGs to `<runDir>/screenshots/`.
- Find the newest screenshot (`ls -t "<runDir>/screenshots" | head -n 1`) and
  open it with your image reading tool to visually verify screen state, text,
  layout, and alignment.

### Other Applications

- Prefer the app's built-in screenshot hotkey or CLI hook if available.
- Under `gamescope --backend headless`, raw X11 root grabs (`import -window root`
  / `ffmpeg -f x11grab`) may return blank frames for Vulkan/DRM surfaces. If the
  app has no native screenshot hotkey, prefer the [wlroots backend](./wlroots.md)
  (`labwc` + `grim`) instead.

## Step 7 — Clean Exit & Restore State

1. Exit the app cleanly (click Quit / press `Alt+F4` / send `SIGTERM` to the
   launched game process so it flushes state and terminates `gamescope`).
2. Verify no lingering processes remain:

   ```bash
   pgrep -af "gamescope|runClient" || true
   ```

3. Restore `<runDir>/options.txt` from `"$GS_RUN_DIR/options.txt.bak"` if it was
   modified, and confirm `git status` shows no unintended tracked changes.
4. Remove `"$GS_RUN_DIR"` once logs and temporary binaries are no longer needed.

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `Failed to connect to wayland socket: wayland-1` | Host `WAYLAND_DISPLAY` leaked into `gamescope` | Always run with `env -u WAYLAND_DISPLAY` and an isolated `XDG_RUNTIME_DIR` |
| `xctl: cannot open DISPLAY` | Wrong display number or `gamescope` exited early | Re-check `Starting Xwayland on :<N>` and errors in `gamescope.log` |
| Clicks miss buttons in Minecraft | Different `guiScale` or windowed mode | Set `fullscreen:true` temporarily, take an `F2` probe shot, and measure coordinates on that PNG |
| Blank / black X11 root screenshots | Vulkan/DRM surface readback under headless `gamescope` | Use app's native screenshot hotkey (`F2` in Minecraft), or switch to the [wlroots backend](./wlroots.md) (`labwc` + `grim`) |
| `gamescope` ends with `SIGSEGV` after the game quit normally | `gamescope` can crash during its own shutdown (seen on NVIDIA) | Judge the run by the game's log (e.g., `Stopping!` and `BUILD SUCCESSFUL`), not by the exit code of `gamescope` |
| Sound plays on host speakers | App ignored `ALSOFT_DRIVERS=null` | Ensure `SDL_AUDIODRIVER=dummy PULSE_SERVER=/nonexistent PIPEWIRE_REMOTE=/nonexistent` are set |
