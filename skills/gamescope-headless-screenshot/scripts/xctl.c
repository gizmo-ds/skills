#include <X11/Xlib.h>
#include <X11/extensions/XTest.h>
#include <X11/keysym.h>
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static void press_key_mods(Display *d, KeySym ks, int shift, int ctrl, int alt) {
    KeyCode kc = XKeysymToKeycode(d, ks);
    KeyCode sh_kc = XKeysymToKeycode(d, XK_Shift_L);
    KeyCode ct_kc = XKeysymToKeycode(d, XK_Control_L);
    KeyCode al_kc = XKeysymToKeycode(d, XK_Alt_L);
    if (!kc) {
        fprintf(stderr, "xctl: unmapped keysym 0x%lx\n", (unsigned long)ks);
        return;
    }
    if (ctrl && ct_kc) XTestFakeKeyEvent(d, ct_kc, True, CurrentTime);
    if (alt && al_kc) XTestFakeKeyEvent(d, al_kc, True, CurrentTime);
    if (shift && sh_kc) XTestFakeKeyEvent(d, sh_kc, True, CurrentTime);

    XTestFakeKeyEvent(d, kc, True, CurrentTime);
    XTestFakeKeyEvent(d, kc, False, CurrentTime);

    if (shift && sh_kc) XTestFakeKeyEvent(d, sh_kc, False, CurrentTime);
    if (alt && al_kc) XTestFakeKeyEvent(d, al_kc, False, CurrentTime);
    if (ctrl && ct_kc) XTestFakeKeyEvent(d, ct_kc, False, CurrentTime);

    XFlush(d);
    usleep(30000);
}

static void type_char(Display *d, unsigned char c) {
    if (c == ' ') { press_key_mods(d, XK_space, 0, 0, 0); return; }
    if (c == '\n') { press_key_mods(d, XK_Return, 0, 0, 0); return; }
    if (c == '\t') { press_key_mods(d, XK_Tab, 0, 0, 0); return; }
    if (c >= 'A' && c <= 'Z') {
        char buf[2] = { (char)tolower(c), 0 };
        press_key_mods(d, XStringToKeysym(buf), 1, 0, 0);
        return;
    }
    if ((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9')) {
        char buf[2] = { (char)c, 0 };
        press_key_mods(d, XStringToKeysym(buf), 0, 0, 0);
        return;
    }

    switch (c) {
        case '-': press_key_mods(d, XK_minus, 0, 0, 0); return;
        case '_': press_key_mods(d, XK_minus, 1, 0, 0); return;
        case '=': press_key_mods(d, XK_equal, 0, 0, 0); return;
        case '+': press_key_mods(d, XK_equal, 1, 0, 0); return;
        case '.': press_key_mods(d, XK_period, 0, 0, 0); return;
        case '>': press_key_mods(d, XK_period, 1, 0, 0); return;
        case ',': press_key_mods(d, XK_comma, 0, 0, 0); return;
        case '<': press_key_mods(d, XK_comma, 1, 0, 0); return;
        case '/': press_key_mods(d, XK_slash, 0, 0, 0); return;
        case '?': press_key_mods(d, XK_slash, 1, 0, 0); return;
        case ';': press_key_mods(d, XK_semicolon, 0, 0, 0); return;
        case ':': press_key_mods(d, XK_semicolon, 1, 0, 0); return;
        case '\'': press_key_mods(d, XK_apostrophe, 0, 0, 0); return;
        case '"': press_key_mods(d, XK_apostrophe, 1, 0, 0); return;
        case '[': press_key_mods(d, XK_bracketleft, 0, 0, 0); return;
        case '{': press_key_mods(d, XK_bracketleft, 1, 0, 0); return;
        case ']': press_key_mods(d, XK_bracketright, 0, 0, 0); return;
        case '}': press_key_mods(d, XK_bracketright, 1, 0, 0); return;
        case '\\': press_key_mods(d, XK_backslash, 0, 0, 0); return;
        case '|': press_key_mods(d, XK_backslash, 1, 0, 0); return;
        case '`': press_key_mods(d, XK_grave, 0, 0, 0); return;
        case '~': press_key_mods(d, XK_grave, 1, 0, 0); return;
        case '!': press_key_mods(d, XK_1, 1, 0, 0); return;
        case '@': press_key_mods(d, XK_2, 1, 0, 0); return;
        case '#': press_key_mods(d, XK_3, 1, 0, 0); return;
        case '$': press_key_mods(d, XK_4, 1, 0, 0); return;
        case '%': press_key_mods(d, XK_5, 1, 0, 0); return;
        case '^': press_key_mods(d, XK_6, 1, 0, 0); return;
        case '&': press_key_mods(d, XK_7, 1, 0, 0); return;
        case '*': press_key_mods(d, XK_8, 1, 0, 0); return;
        case '(': press_key_mods(d, XK_9, 1, 0, 0); return;
        case ')': press_key_mods(d, XK_0, 1, 0, 0); return;
        default:
            fprintf(stderr, "xctl: unsupported char 0x%02x\n", c);
            return;
    }
}

static int send_key_spec(Display *d, const char *spec) {
    int shift = 0, ctrl = 0, alt = 0;
    const char *p = spec;
    while (1) {
        if (!strncmp(p, "Shift+", 6)) { shift = 1; p += 6; }
        else if (!strncmp(p, "Ctrl+", 5)) { ctrl = 1; p += 5; }
        else if (!strncmp(p, "Control+", 8)) { ctrl = 1; p += 8; }
        else if (!strncmp(p, "Alt+", 4)) { alt = 1; p += 4; }
        else break;
    }
    KeySym ks = XStringToKeysym(p);
    if (ks == NoSymbol) {
        fprintf(stderr, "xctl: unknown keysym '%s'\n", p);
        return 3;
    }
    press_key_mods(d, ks, shift, ctrl, alt);
    return 0;
}

static void click_button(Display *d, int x, int y, unsigned int button) {
    XTestFakeMotionEvent(d, -1, x, y, CurrentTime);
    XFlush(d);
    usleep(80000);
    XTestFakeButtonEvent(d, button, True, CurrentTime);
    XTestFakeButtonEvent(d, button, False, CurrentTime);
    XFlush(d);
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr,
                "usage:\n"
                "  xctl move X Y\n"
                "  xctl click X Y\n"
                "  xctl rclick X Y\n"
                "  xctl scroll up|down [N]\n"
                "  xctl key [Ctrl+|Alt+|Shift+]KEYSYM\n"
                "  xctl type TEXT\n");
        return 2;
    }

    Display *d = XOpenDisplay(NULL);
    if (!d) {
        fprintf(stderr, "xctl: cannot open DISPLAY='%s'\n",
                getenv("DISPLAY") ? getenv("DISPLAY") : "(unset)");
        return 1;
    }

    int rc = 0;
    if (!strcmp(argv[1], "move") && argc == 4) {
        XTestFakeMotionEvent(d, -1, atoi(argv[2]), atoi(argv[3]), CurrentTime);
        XFlush(d);
    } else if (!strcmp(argv[1], "click") && argc == 4) {
        click_button(d, atoi(argv[2]), atoi(argv[3]), 1);
    } else if (!strcmp(argv[1], "rclick") && argc == 4) {
        click_button(d, atoi(argv[2]), atoi(argv[3]), 3);
    } else if (!strcmp(argv[1], "scroll") && (argc == 3 || argc == 4)) {
        unsigned int btn = !strcmp(argv[2], "up") ? 4 : !strcmp(argv[2], "down") ? 5 : 0;
        if (!btn) {
            fprintf(stderr, "xctl: scroll direction must be 'up' or 'down'\n");
            rc = 2;
        } else {
            int count = argc == 4 ? atoi(argv[3]) : 1;
            if (count < 1) count = 1;
            for (int i = 0; i < count; i++) {
                XTestFakeButtonEvent(d, btn, True, CurrentTime);
                XTestFakeButtonEvent(d, btn, False, CurrentTime);
                XFlush(d);
                usleep(40000);
            }
        }
    } else if (!strcmp(argv[1], "key") && argc == 3) {
        rc = send_key_spec(d, argv[2]);
    } else if (!strcmp(argv[1], "type") && argc == 3) {
        for (const unsigned char *p = (const unsigned char *)argv[2]; *p; p++) {
            type_char(d, *p);
        }
    } else {
        fprintf(stderr, "xctl: invalid arguments\n");
        rc = 2;
    }

    XCloseDisplay(d);
    return rc;
}
