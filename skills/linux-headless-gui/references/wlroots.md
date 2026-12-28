# wlroots Headless Backend (`labwc` / `cage` / `sway` + `grim`)

Default backend for Linux desktop GUI apps: native Wayland, XWayland, GTK, Qt,
Electron, multi-window apps, dialogs, menus, and OpenGL/Vulkan apps that need
reliable full-frame screenshots via `grim`. For Minecraft client GUIs, follow
[Minecraft Clients](#minecraft-clients-cage) instead of Steps 1–4.

## Prerequisites

```bash
command -v grim python3 && (command -v labwc || command -v cage || command -v sway)
```

- **Compositor**: `labwc` is preferred (full floating window manager with
  XWayland and multi-window support). Use `cage` for single-window kiosk apps,
  or `sway` if preferred.
- **Screenshot**: `grim` (uses `zwlr_screencopy_manager_v1`—captures
  composited OpenGL/Vulkan/Wayland/XWayland surfaces without black frames).
- **Control helper**: [../scripts/wlrctl.py](../scripts/wlrctl.py) uses only
  the Python 3 standard library—no compiler, C headers, `wtype`, or `wlr-randr`
  required.

## Step 1 — Prepare Isolated Runtime & Clean Config

Create a private `XDG_RUNTIME_DIR` and an empty compositor config directory so
the headless session never touches the host display or runs the user's personal
autostart scripts:

```bash
WLR_RUN=$(mktemp -d /tmp/wlr-runtime.XXXXXX)
chmod 700 "$WLR_RUN"
mkdir -p "$WLR_RUN/labwc-cfg"
```

## Step 2 — Launch Headless Compositor (Isolated & Muted)

Start `labwc` in the background with `WLR_BACKENDS=headless`:

```bash
env -u WAYLAND_DISPLAY -u DISPLAY \
  XDG_RUNTIME_DIR="$WLR_RUN" \
  WLR_BACKENDS=headless \
  WLR_LIBINPUT_NO_DEVICES=1 \
  PULSE_SERVER=/nonexistent \
  PIPEWIRE_REMOTE=/nonexistent \
  labwc -d -C "$WLR_RUN/labwc-cfg" > "$WLR_RUN/labwc.log" 2>&1
```

Wait until the virtual Wayland socket appears (typically <0.5s):

```bash
WL_DISP=$(basename "$(ls "$WLR_RUN"/wayland-* 2>/dev/null | grep -v '\.lock$' | head -n 1)")
echo "WAYLAND_DISPLAY=$WL_DISP"
```

Optional checks in `"$WLR_RUN/labwc.log"`:
- **GPU acceleration**: verify `Opening DRM render node` and `GL renderer:`.
- **Virtual XWayland display** (only for X11-only apps): extract `:<N>` from
  `grep "xwayland is running on display" "$WLR_RUN/labwc.log"`.

> **Single-window alternative (`cage`)**: If `labwc` is unavailable and the
> target is a single-window app, launch it directly inside `cage`:
> `env -u WAYLAND_DISPLAY -u DISPLAY XDG_RUNTIME_DIR="$WLR_RUN" WLR_BACKENDS=headless WLR_LIBINPUT_NO_DEVICES=1 PULSE_SERVER=/nonexistent PIPEWIRE_REMOTE=/nonexistent cage -- <launch-command> > "$WLR_RUN/cage.log" 2>&1`

## Step 3 — Inspect Session & Set Target Resolution

Define a helper wrapper so every command strictly targets the isolated headless
compositor:

```bash
WLRCTL="<skill-dir>/scripts/wlrctl.py"

run_wl() {
  env -u DISPLAY XDG_RUNTIME_DIR="$WLR_RUN" WAYLAND_DISPLAY="$WL_DISP" "$@"
}
```

Inspect outputs and verify virtual-input / output-management protocols:

```bash
run_wl python3 "$WLRCTL" info
```

`HEADLESS-1` defaults to `1280x720`. Resize to any target resolution (e.g.,
`1920x1080`) before launching the app:

```bash
run_wl python3 "$WLRCTL" resize 1920 1080
```

## Step 4 — Launch the Target GUI Application

```bash
run_wl env \
  ALSOFT_DRIVERS=null \
  SDL_AUDIODRIVER=dummy \
  PULSE_SERVER=/nonexistent \
  PIPEWIRE_REMOTE=/nonexistent \
  <launch-command> > "$WLR_RUN/app.log" 2>&1
```

- **X11-only apps**: pass `DISPLAY=:<N>` (the XWayland display from Step 2)
  instead of `-u DISPLAY`.
- **Electron / Chromium apps**: pass `--ozone-platform=wayland` (or use the
  virtual XWayland `DISPLAY`).
- Wait ~0.5–1.5s for the window to map and render, then take a baseline
  screenshot (Step 6) to inspect layout and exact coordinates.

## Step 5 — Drive UI with `wlrctl.py`

Send pointer and keyboard events directly over the isolated Wayland socket (no
root permissions, no host cursor movement, no host focus loss):

```bash
run_wl python3 "$WLRCTL" move 960 540
run_wl python3 "$WLRCTL" click 960 540
run_wl python3 "$WLRCTL" rclick 960 540
run_wl python3 "$WLRCTL" mclick 960 540
run_wl python3 "$WLRCTL" dblclick 960 540
run_wl python3 "$WLRCTL" drag 500 300 800 300
run_wl python3 "$WLRCTL" scroll down 3
run_wl python3 "$WLRCTL" scroll up 3
run_wl python3 "$WLRCTL" key Tab
run_wl python3 "$WLRCTL" key Return
run_wl python3 "$WLRCTL" key Escape
run_wl python3 "$WLRCTL" key Ctrl+a
run_wl python3 "$WLRCTL" key Alt+F4
run_wl python3 "$WLRCTL" type "hello world"
```

Tips:
- Coordinates are output pixels matching `wlrctl.py info` (`0..W-1`, `0..H-1`).
- Wait ~0.2–0.5s after screen transitions before sending the next input or
  capturing.
- For **non-ASCII / Unicode text** (such as CJK), pipe text into
  `run_wl wl-copy` and paste with `run_wl python3 "$WLRCTL" key Ctrl+v`.

## Step 6 — Capture & Inspect Screenshots

Save finalized screenshots to the user's requested path, or create a separate
output directory that survives cleanup of `WLR_RUN`:

```bash
OUT_DIR=$(mktemp -d /tmp/wlr-screenshots.XXXXXX)

# Full virtual screen
run_wl grim "$OUT_DIR/screen-01.png"

# Optional cropped region: "X,Y WxH"
run_wl grim -g "400,200 800x600" "$OUT_DIR/region-01.png"
```

Open captured PNGs with your image reading tool to verify rendering, layout,
and state, and share their full paths with the user.

## Step 7 — Clean Exit & Verification

1. Close the app cleanly (`run_wl python3 "$WLRCTL" key Alt+F4` or `SIGTERM` to
   the app PID), then terminate the compositor (`kill "$COMPOSITOR_PID"`).
2. Verify no lingering processes remain:

   ```bash
   pgrep -af "$WLR_RUN" || true
   ```

3. Remove `"$WLR_RUN"` once logs are no longer needed, keeping `"$OUT_DIR"`.

## Minecraft Clients (`cage`)

`cage` fills the output with the game window, so window coordinates equal output
coordinates. It exits together with the game and returns its exit code. In
`labwc` the window floats, and every click needs the window offset.

1. **Find the run command and directory.** Check `settings.gradle(.kts)` or
   `stonecutter.gradle.kts` for the client task (e.g., `./gradlew runClient` or
   `./gradlew :<version>-<loader>:runClient`). The run directory contains
   `options.txt` (commonly `run/` or `runs/client/`).
2. **Prepare `options.txt`.** Back it up if it exists, then set these keys. On a
   first launch, create the file with them:

   ```text
   onboardAccessibility:false
   narrator:0
   fullscreen:false
   guiScale:2
   ```

   The first two skip the first-launch screen and its narrator, which can crash
   the game when audio is blocked.
3. **Launch** as a background task:

   ```bash
   WLR_RUN=$(mktemp -d /tmp/wlr-runtime.XXXXXX)
   chmod 700 "$WLR_RUN"
   env -u WAYLAND_DISPLAY -u DISPLAY -u CI \
     XDG_RUNTIME_DIR="$WLR_RUN" \
     WLR_BACKENDS=headless \
     WLR_LIBINPUT_NO_DEVICES=1 \
     ALSOFT_DRIVERS=null \
     SDL_AUDIODRIVER=dummy \
     PULSE_SERVER=/nonexistent \
     PIPEWIRE_REMOTE=/nonexistent \
     cage -- <launch-command> > "$WLR_RUN/cage.log" 2>&1
   ```

   `-u CI` stops Fabric Loom from requiring `xvfb-run`.
4. **Connect.** Wait for the socket, set `WL_DISP` as in Step 2, define `run_wl`
   and resize as in Step 3. Resize before the game window opens.
5. **Verify startup.** The log must show `OpenAL initialized on device No Output`.
   Input sent while the loading overlay is still fading out is ignored.
6. **Interact and capture** with Steps 5 and 6. Both `grim` and Minecraft's own
   `F2` (saved to `<runDir>/screenshots/`) work at full resolution.
7. **Quit** through **Quit Game** on the title screen, wait for `cage` to exit
   and check its exit code. Restore `options.txt` and remove `"$WLR_RUN"`.

Turning the camera in a world needs pointer lock and relative motion, which
`wlrctl.py` does not send. Use the [gamescope backend](./gamescope.md) for that.

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| App opens on the host desktop instead of offscreen | Host `WAYLAND_DISPLAY` or `DISPLAY` leaked | Unset both (`env -u WAYLAND_DISPLAY -u DISPLAY`) when starting the compositor, and pass `XDG_RUNTIME_DIR="$WLR_RUN" WAYLAND_DISPLAY="$WL_DISP"` to the app |
| Personal status bar / autostart apps run inside headless `labwc` | `labwc` loaded `~/.config/labwc` | Always pass `-C "$WLR_RUN/labwc-cfg"` pointing to an empty directory |
| `wlrctl: Wayland socket not found` | Compositor has not finished starting or exited early | Inspect `"$WLR_RUN/labwc.log"` and wait until `$WLR_RUN/wayland-*` exists |
| X11-only app fails with `cannot open display` | `DISPLAY` was unset for an X11 app | Read `xwayland is running on display :<N>` from `"$WLR_RUN/labwc.log"` and pass `DISPLAY=:<N>` |
| `wlrctl: Unsupported non-ASCII/control character` | `wlrctl.py type` supports printable ASCII | Pipe UTF-8 text into `run_wl wl-copy` and paste with `run_wl python3 "$WLRCTL" key Ctrl+v` |
| `cage` stays alive after `SIGTERM` | `cage` waits for its child process to exit | Terminate the child app PID (or send `Alt+F4`) first, then kill `cage` if still running |
| Minecraft exits during its first launch with a PulseAudio error | The narrator spoke while audio was blocked | Set `onboardAccessibility:false` and `narrator:0` in `options.txt` before launching |
| `runClient` fails because `xvfb-run` is missing | Fabric Loom detected `CI` | Launch with `env -u CI` |
| Sound plays on host speakers | App ignored `PULSE_SERVER` / `PIPEWIRE_REMOTE` | Set `ALSOFT_DRIVERS=null SDL_AUDIODRIVER=dummy PULSE_SERVER=/nonexistent PIPEWIRE_REMOTE=/nonexistent` |
