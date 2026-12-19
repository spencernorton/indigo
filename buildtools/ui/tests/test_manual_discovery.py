#!/usr/bin/env python3
"""Run the actual Library scan against nested, changing and damaged listings."""

import os
from pathlib import Path
import shlex
import subprocess
import tempfile

from test_cheats_gx_stream import extract_function

SOURCE = Path(__file__).resolve().parents[3] / "cube/swiss/source"
STUBS = r"""
#include <assert.h>
#include <stdlib.h>
#include <string.h>
#include "ui_gameflow_library.h"
#include "ui_content.h"
enum { DEVICE_CUR, BUTTON_B, IS_FILE, IS_DIR };
enum scenario { NORMAL, STOP, SWITCH, BROKEN, DEEP };
static enum scenario run;
typedef struct { const char *name; int fileType, closed; } file_handle;
typedef struct { char gameId[7]; } uiGameflowResolverEntry_t;
typedef struct {
    int (*readDir)(file_handle *, file_handle **, int);
    void (*closeFile)(file_handle *);
    int seekFile;
} DEVICEHANDLER_INTERFACE;
static DEVICEHANDLER_INTERFACE *devices[1];
static int reads, closed, images, pending;
static int padsButtonsHeld(void) { return 0; }
static int padsButtonsTaken(int mask) {
    int result = pending & mask;
    pending &= ~mask;
    return result;
}
static const char *getRelativeName(const char *s) { return s; }
static int homeLibraryOn(DEVICEHANDLER_INTERFACE *d, file_handle *root) {
    root->name = "games";
    return d != NULL;
}
static void release(file_handle *file) {
    assert(!file->closed++);
    closed++;
}
static int gameflowReadResolverHeader(file_handle *file, uiGameflowResolverEntry_t *header) {
    images++;
    memcpy(header->gameId, "GABC01", 7);
    return run != BROKEN || strcmp(file->name, "disc2.iso");
}
static int listing(file_handle *dir, file_handle **out, int type) {
    static const file_handle root[] = {
        {"..", IS_DIR}, {"first.iso", IS_FILE}, {"group", IS_DIR}, {"readme.txt", IS_FILE}
    };
    static const file_handle child[] = {
        {"Other [GXYZ02]", IS_DIR}, {"disc2.iso", IS_FILE}
    };
    (void)type;
    reads++;
    if(run == STOP) pending = BUTTON_B;
    if(run == SWITCH && reads == 2) devices[0] = NULL;
    int top = !strcmp(dir->name, "games") || run == DEEP;
    size_t bytes = top ? sizeof(root) : sizeof(child);
    *out = malloc(bytes);
    memcpy(*out, top ? root : child, bytes);
    return (int)(bytes / sizeof(file_handle));
}
"""
CHECKS = r"""
static void check(enum scenario mode, size_t cap, int found, int partial, int cancel,
                  int dirs, int releases, int headers) {
    DEVICEHANDLER_INTERFACE device = {listing, release, 1};
    char ids[2][7] = {{0}};
    bool skipped, stopped;
    devices[0] = &device;
    run = mode;
    pending = BUTTON_B;
    reads = closed = images = 0;
    assert(libraryManualIds(ids, cap, &skipped, &stopped) == (size_t)found);
    assert(skipped == partial && stopped == cancel);
    assert(reads == dirs && closed == releases && images == headers);
    if(found) assert(!strcmp(ids[0], "GABC01"));
    if(found == 2) assert(!strcmp(ids[1], "GXYZ02"));
}
int main(void) {
    check(NORMAL, 2, 2, 0, 0, 2, 6, 2);
    check(NORMAL, 1, 1, 1, 0, 2, 6, 1);
    check(STOP,   2, 0, 1, 1, 1, 4, 0);
    check(SWITCH, 2, 1, 1, 1, 2, 6, 1);
    check(BROKEN, 2, 2, 1, 0, 2, 6, 2);
    check(DEEP,   2, 1, 1, 0, 8, 32, 8);
    return 0;
}
"""


def main():
    scan = extract_function((SOURCE / "swiss.c").read_text(), "size_t libraryManualIds(")
    gui = SOURCE / "gui"
    with tempfile.TemporaryDirectory() as tmp:
        driver, test = Path(tmp, "check.c"), Path(tmp, "check")
        driver.write_text(STUBS + scan + CHECKS)
        subprocess.run([*shlex.split(os.environ.get("CC", "cc")), "-std=gnu11", "-I", gui,
                        driver, gui / "ui_content.c", gui / "ui_update.c",
                        gui / "ui_gameflow_library.c", "-o", test], check=True)
        subprocess.run([test], check=True)
    print("Manual scan passed nested IDs, two discs, cancellation, source swap and bounds")


if __name__ == "__main__":
    main()
