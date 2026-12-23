#!/usr/bin/env python3
"""Run the real pack cache/reader over pthreads and controlled device reads.

No console or images are needed: CMPR transport is byte-exact. The device can
hold a read in flight while the menu pauses, replaces a window or cancels.
The ordinary cache suite separately covers the complete format/CRC contract.
"""

import argparse
import os
from pathlib import Path
import resource
import shlex
import subprocess
import tempfile

from test_cheats_gx_stream import extract_function

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
GUI = ROOT / "cube/swiss/source/gui"

STUBS = {
    "gccore.h": """
#ifndef ARTWORK_GCCORE_STUB_H
#define ARTWORK_GCCORE_STUB_H
#include <stdint.h>
typedef uint8_t u8;
typedef uint32_t u32;
typedef int32_t s32;
typedef uint64_t u64;
#endif
""",
    "ogc/lwp.h": """
#include <gccore.h>
typedef u32 lwp_t;
#define LWP_THREAD_NULL 0xffffffffu
#define LWP_PRIO_NORMAL 64
s32 LWP_CreateThread(lwp_t *, void *(*)(void *), void *, void *, u32, u8);
s32 LWP_JoinThread(lwp_t, void **);
""",
    "ogc/semaphore.h": """
#include <gccore.h>
#define sem_t artworkSem_t
typedef u32 sem_t;
s32 LWP_SemInit(sem_t *, u32, u32);
s32 LWP_SemWait(sem_t);
s32 LWP_SemPost(sem_t);
s32 LWP_SemDestroy(sem_t);
""",
}



UI540_TEST_SRC = r"""
#define _POSIX_C_SOURCE 200809L
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef int32_t s32;
typedef uint64_t u64;
typedef float f32;
typedef u32 lwp_t;
#define LWP_THREAD_NULL 0xffffffffu
#define ATTRIBUTE_ALIGN(x) __attribute__((aligned(x)))
#define UI_EXPERIMENTAL_540P 1
#define SYS_HOTRESET 1
#define GX_TRUE 1
#define GX_FALSE 0
#define GX_ALWAYS 7
#define GX_AOP_AND 0
#define GX_BM_NONE 0
#define GX_BL_ONE 1
#define GX_BL_ZERO 0
#define GX_LO_COPY 3
#define GX_CULL_NONE 0
#define GX_COLOR0A0 4
#define GX_DISABLE 0
#define GX_SRC_REG 0
#define GX_SRC_VTX 1
#define GX_LIGHTNULL 0
#define GX_DF_NONE 0
#define GX_AF_NONE 0
#define GX_TEVSTAGE0 0
#define GX_TEXCOORDNULL 0xff
#define GX_TEXMAP_NULL 0xff
#define GX_PASSCLR 4
#define GX_VA_POS 9
#define GX_VA_CLR0 11
#define GX_DIRECT 1
#define GX_VTXFMT0 0
#define GX_POS_XYZ 1
#define GX_F32 4
#define GX_CLR_RGBA 1
#define GX_RGBA8 5
#define GX_QUADS 0x80
#define GX_ORTHOGRAPHIC 1
#define GX_PNMTX0 0
#define GX_MT_DL_SAVE_CTX 1
#define BUTTON_L 1u
#define BUTTON_R 2u
#define BUTTON_A 4u
#define BUTTON_B 8u
#define ALIGN_CENTER 1

typedef struct { u8 r, g, b, a; } GXColor;
typedef float Mtx[3][4];
typedef float Mtx44[4][4];
typedef struct {
    u32 viTVMode;
    u16 fbWidth, efbHeight, xfbHeight, viXOrigin, viYOrigin, viWidth, viHeight;
} GXRModeObj;

static GXRModeObj TVNtsc480Prog = { .viTVMode = 2, .fbWidth = 640, .efbHeight = 480, .xfbHeight = 480, .viWidth = 640, .viHeight = 480 };
typedef struct { int uiVMode; } swissSettings_t;
static swissSettings_t swissSettings;

static atomic_uint fakeNowMs;
static atomic_uint resetCalls;
static atomic_uint heldButtons;
static atomic_bool allowFallbackVideo;
static atomic_bool failWatchdogCreate;
static atomic_bool enableKeepRaceHook;
static atomic_bool keepRaceHookHit;
static GXRModeObj * _Atomic currentMode;
static pthread_t wdPthread;
static bool wdAlive;

/* Deterministic pause gate right before watchdog_commit_lock()! */
static pthread_mutex_t gateMu = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t gateCv = PTHREAD_COND_INITIALIZER;
static bool pauseBeforeCommit, watchdogPaused, watchdogRelease;

static void watchdog_commit_lock_hook(void) {
    pthread_mutex_lock(&gateMu);
    if (pauseBeforeCommit) {
        watchdogPaused = true;
        pthread_cond_broadcast(&gateCv);
        while (!watchdogRelease) pthread_cond_wait(&gateCv, &gateMu);
    }
    pthread_mutex_unlock(&gateMu);
}

static u64 gettime(void) { return (u64)atomic_load(&fakeNowMs); }
static u32 ticks_to_millisecs(u64 t) { return (u32)t; }
static u32 ticks_to_microsecs(u64 t) { return (u32)(t * 1000u); }
static u64 diff_ticks(u64 a, u64 b) { return b - a; }
static void DCFlushRange(void *p, u32 n) { (void)p; (void)n; }
static void DCInvalidateRange(void *p, u32 n) { (void)p; (void)n; }
static int getRawDTVStatus(void) { return 1; }
static float VIDEO_GetRetraceRate(void) { return 60.0f; }
static GXRModeObj *getVideoMode(void) { return atomic_load(&currentMode); }
static GXRModeObj *getVideoModeFromSwissSetting(int s) { (void)s; return &TVNtsc480Prog; }
static void setVideoMode(GXRModeObj *m) {
    if (m == &TVNtsc480Prog && !atomic_load(&allowFallbackVideo)) return;
    atomic_store(&currentMode, m);
}
static void updateVideoMode(GXRModeObj *m) { atomic_store(&currentMode, m); }
static u32 padsButtonsHeld(void) { return atomic_load(&heldButtons); }
static void SYS_ResetSystem(int a, int b, int c) { (void)a; (void)b; (void)c; atomic_fetch_add(&resetCalls, 1u); }
static void print_debug(const char *fmt, ...) { (void)fmt; }
static void drawStringMedium(int x, int y, const char *s, float sc, int al, GXColor c) { (void)x;(void)y;(void)s;(void)sc;(void)al;(void)c; }
static void GX_SetCurrentGXThread(void) {}
static void GX_SetMisc(int a, int b) { (void)a; (void)b; }
static void GX_BeginDispList(void *p, u32 n) { (void)p; (void)n; }
static u32 GX_EndDispList(void) { return 64u; }
static void GX_CallDispList(void *p, u32 n) { (void)p; (void)n; }
static void GX_SetScissorBoxOffset(int x, int y) { (void)x; (void)y; }
static void GX_SetViewport(float a, float b, float c, float d, float e, float f) { (void)a;(void)b;(void)c;(void)d;(void)e;(void)f; }
static void GX_SetScissor(u32 a, u32 b, u32 c, u32 d) { (void)a;(void)b;(void)c;(void)d; }
static void guOrtho(Mtx44 m, f32 a, f32 b, f32 c, f32 d, f32 e, f32 f) { (void)m;(void)a;(void)b;(void)c;(void)d;(void)e;(void)f; }
static void guMtxIdentity(Mtx m) { (void)m; }
static void GX_LoadProjectionMtx(Mtx44 m, u8 t) { (void)m;(void)t; }
static void GX_LoadPosMtxImm(Mtx m, u32 i) { (void)m;(void)i; }
static void GX_SetCurrentMtx(u32 i) { (void)i; }
static void GX_SetZMode(u8 a, u8 b, u8 c) { (void)a;(void)b;(void)c; }
static void GX_SetColorUpdate(u8 a) { (void)a; }
static void GX_SetAlphaCompare(u8 a, u8 b, u8 c, u8 d, u8 e) { (void)a;(void)b;(void)c;(void)d;(void)e; }
static void GX_SetBlendMode(u8 a, u8 b, u8 c, u8 d) { (void)a;(void)b;(void)c;(void)d; }
static void GX_SetCullMode(u8 a) { (void)a; }
static void GX_SetNumChans(u8 a) { (void)a; }
static void GX_SetChanCtrl(u32 a, u8 b, u8 c, u8 d, u32 e, u8 f, u8 g) { (void)a;(void)b;(void)c;(void)d;(void)e;(void)f;(void)g; }
static void GX_SetNumTexGens(u8 a) { (void)a; }
static void GX_SetNumIndStages(u8 a) { (void)a; }
static void GX_SetNumTevStages(u8 a) { (void)a; }
static void GX_SetTevOrder(u8 a, u8 b, u8 c, u8 d) { (void)a;(void)b;(void)c;(void)d; }
static void GX_SetTevOp(u8 a, u8 b) { (void)a;(void)b; }
static void GX_ClearVtxDesc(void) {}
static void GX_SetVtxDesc(u8 a, u8 b) { (void)a;(void)b; }
static void GX_SetVtxAttrFmt(u8 a, u8 b, u8 c, u8 d, u8 e) { (void)a;(void)b;(void)c;(void)d;(void)e; }
static void GX_Begin(u8 a, u8 b, u16 c) { (void)a;(void)b;(void)c; }
static void GX_Position3f32(f32 x, f32 y, f32 z) { (void)x;(void)y;(void)z; }
static void GX_Color4u8(u8 r, u8 g, u8 b, u8 a) { (void)r;(void)g;(void)b;(void)a; }
static void GX_End(void) {}
static void GX_SetDispCopyYScale(f32 y) { (void)y; }
static void GX_SetDispCopySrc(u16 a, u16 b, u16 c, u16 d) { (void)a;(void)b;(void)c;(void)d; }
static void GX_SetDispCopyDst(u16 a, u16 b) { (void)a;(void)b; }
static void GX_CopyDisp(void *p, u8 c) { (void)p;(void)c; }
static s32 LWP_CreateThread(lwp_t *t, void *(*fn)(void *), void *arg, void *stk, u32 sz, u8 prio) {
    (void)stk; (void)sz; (void)prio;
    assert(!wdAlive);
    if (atomic_load(&failWatchdogCreate)) return -1;
    *t = 1u;
    wdAlive = true;
    return pthread_create(&wdPthread, NULL, fn, arg);
}
static s32 LWP_JoinThread(lwp_t t, void **val) {
    assert(t == 1u && wdAlive);
    assert(pthread_join(wdPthread, val) == 0);
    wdAlive = false;
    return 0;
}

#define usleep(x) usleep(100)
static void keep_race_hook(void);
#include "ui_540p_sut.c"

static void keep_race_hook(void) {
    if (!atomic_load(&enableKeepRaceHook)) return;
    atomic_store(&keepRaceHookHit, true);
    /* Renderer already observed state == TRIAL; pause here until watchdog wins
     * TRIAL -> FALLBACK_ARMING -> FALLBACK, then let renderer attempt keep CAS. */
    atomic_store(&fakeNowMs, 17000u);
    while (atomic_load(&state) != FALLBACK) usleep(100);
}

static void start_trial(void) {
    atomic_store(&fakeNowMs, 1000u);
    atomic_store(&resetCalls, 0u);
    atomic_store(&heldButtons, 0u);
    atomic_store(&allowFallbackVideo, true);
    atomic_store(&currentMode, &TVNtsc480Prog);
    char *argv[] = {"swiss", "Experimental540p=Trial"};
    UI540_Request(2, argv);
    UI540_BeginFrame();
    assert(UI540_Active());
    assert(atomic_load(&state) == TRIAL);
}

static void arm_watchdog_pause(void) {
    pthread_mutex_lock(&gateMu);
    pauseBeforeCommit = true;
    watchdogPaused = false;
    watchdogRelease = false;
    pthread_mutex_unlock(&gateMu);
}

static void wait_watchdog_paused(void) {
    pthread_mutex_lock(&gateMu);
    while (!watchdogPaused) pthread_cond_wait(&gateCv, &gateMu);
    pthread_mutex_unlock(&gateMu);
}

static void release_watchdog_pause(void) {
    pthread_mutex_lock(&gateMu);
    pauseBeforeCommit = false;
    watchdogRelease = true;
    pthread_cond_broadcast(&gateCv);
    pthread_mutex_unlock(&gateMu);
}

int main(void) {
    /* Case 1: Watchdog paused right before reset commitment; UI540_Disarm wins -> 0 resets. */
    start_trial();
    arm_watchdog_pause();
    atomic_store(&fakeNowMs, 17000u); /* past 15s trial -> watchdog moves TRIAL -> FALLBACK */
    while (atomic_load(&state) != FALLBACK) usleep(100);
    atomic_store(&fakeNowMs, 20000u); /* past 2s fallback deadline -> watchdog reaches pre-commit pause */
    wait_watchdog_paused();
    UI540_Disarm();
    release_watchdog_pause();
    UI540_WaitDisarmed();
    UI540_FinishShutdown();
    assert(atomic_load(&resetCalls) == 0u);
    assert(atomic_load(&state) == RETURNED);

    /* Case 2: Watchdog paused right before reset commitment; normal 480p recovery wins -> 0 resets. */
    start_trial();
    arm_watchdog_pause();
    atomic_store(&fakeNowMs, 17000u);
    while (atomic_load(&state) != FALLBACK) usleep(100);
    atomic_store(&fakeNowMs, 20000u);
    wait_watchdog_paused();
    UI540_BeginFrame(); /* recovers 480p and publishes RETURNED under watchdog_commit */
    assert(!UI540_Active());
    assert(atomic_load(&state) == RETURNED);
    release_watchdog_pause();
    usleep(5000);
    assert(atomic_load(&resetCalls) == 0u);
    UI540_Disarm();
    UI540_WaitDisarmed();
    UI540_FinishShutdown();

    /* Case 3: No disarm/recovery -> watchdog commits RESETTING and calls SYS_ResetSystem once. */
    start_trial();
    arm_watchdog_pause();
    atomic_store(&fakeNowMs, 17000u);
    while (atomic_load(&state) != FALLBACK) usleep(100);
    atomic_store(&fakeNowMs, 20000u);
    wait_watchdog_paused();
    release_watchdog_pause();
    while (atomic_load(&resetCalls) == 0u) usleep(100);
    assert(atomic_load(&resetCalls) == 1u);
    assert(atomic_load(&state) == RESETTING);
    UI540_Disarm();
    UI540_WaitDisarmed();
    UI540_FinishShutdown();

    /* Case 4: Renderer observes state == TRIAL with L+R+A held, pauses before
     * keep CAS while watchdog publishes FALLBACK -> CAS must fail and preserve FALLBACK. */
    start_trial();
    atomic_store(&allowFallbackVideo, false);
    atomic_store(&keepRaceHookHit, false);
    atomic_store(&enableKeepRaceHook, true);
    atomic_store(&heldButtons, BUTTON_L | BUTTON_R | BUTTON_A);
    UI540_BeginFrame();
    atomic_store(&enableKeepRaceHook, false);
    assert(atomic_load(&keepRaceHookHit));
    assert(atomic_load(&state) == FALLBACK); /* CAS refused to overwrite FALLBACK with KEPT */
    UI540_Disarm();
    UI540_WaitDisarmed();
    atomic_store(&allowFallbackVideo, true);
    UI540_FinishShutdown();

    /* Case 5: Saved-mode activation when LWP_CreateThread fails under XFB allocation
     * pressure must fail closed back to normal 480p via updateVideoMode(). */
    atomic_store(&fakeNowMs, 1000u);
    atomic_store(&heldButtons, 0u);
    atomic_store(&allowFallbackVideo, false);
    atomic_store(&failWatchdogCreate, true);
    swissSettings.uiVMode = 9;
    atomic_store(&currentMode, (GXRModeObj *)UI540_VideoMode());
    assert(UI540_Active());
    UI540_BeginFrame();
    assert(!UI540_Active());
    assert(atomic_load(&state) == FAILED);
    assert(swissSettings.uiVMode == 0);
    atomic_store(&failWatchdogCreate, false);
    atomic_store(&allowFallbackVideo, true);

    puts("ui_540p watchdog commit, disarm, recovery, keep-CAS race and saved-mode fail-closed PASS");
    return 0;
}
"""


def check_menu_boundaries():
    swiss = (GUI.parent / "swiss.c").read_text()
    library = extract_function(swiss, "uiDrawObj_t* renderFileCarousel(")
    start = library.index("(void)padsButtonsTaken(waitButtons);")
    idle = extract_function(library[start:], "while(1)")
    assert idle.index("padsButtonsTaken(waitButtons)") < idle.index("DrawGameflowPollPosters();")
    assert idle.index("CardArt_Poll();") < idle.index("VIDEO_WaitVSync();")
    actions = library[start + library[start:].index(idle) + len(idle):]
    assert actions.index("DrawGameflowPausePosters();") < actions.index("bool openSettings")
    assert "} while(buttons == 0u);\n\t\t\tDrawGameflowPausePosters();" in swiss
    renderer = (GUI / "FrameBufferMagic.c").read_text()
    pause = extract_function(renderer, "void DrawGameflowPausePosters(")
    assert "UIAssets_PauseReads();" in pause
    lab = (GUI / "lab.c").read_text()
    restart = extract_function(lab, "static void lab_restart(")
    assert restart.index("DrawGameflowBlockPosters();") < restart.index("DrawWithVideoLocked(")
    upload = (GUI.parent / "wiiload.c").read_text()
    handler = extract_function(upload, "static void wiiload_handler(")
    assert handler.index("DrawGameflowSuspendSuperRes();") < handler.index("wiiload_read(")
    assert handler.index("DrawGameflowBlockPosters();") < handler.index("DrawWithVideoLocked(")
    assert handler.index("DrawGameflowUnblockPosters();") < handler.index("LWP_ResumeThread(")
    assert handler.index("LWP_ResumeThread(") < handler.index("DrawGameflowResumeSuperRes();")
    video_update = extract_function(renderer, "static void *videoUpdate(")
    unlock_marker = "LWP_MutexUnlock(_videomutex);"
    pos = 0
    unlocks = 0
    while True:
        idx = video_update.find(unlock_marker, pos)
        if idx < 0:
            break
        unlocks += 1
        preceding = video_update[max(0, idx - 320):idx]
        assert "GX_DrawDone();" in preceding, "videoUpdate unlocked _videomutex without preceding GX_DrawDone()"
        pos = idx + len(unlock_marker)
    assert unlocks == 1
    shutdown = extract_function(renderer, "void DrawShutdown(")
    assert (shutdown.index("UI540_Disarm();")
            < shutdown.index("UI540_WaitDisarmed();")
            < shutdown.index("DrawGameflowCancelPosters();")
            < shutdown.index("UIAssets_DisposeAfterVideoStop();")
            < shutdown.index("UIStills_DisposeAfterVideoStop();")
            < shutdown.index("UIDiscs_DisposeAfterVideoStop();")
            < shutdown.index("LWP_MutexDestroy(mutex);")
            < shutdown.index("GX_SetCurrentGXThread();")
            < shutdown.index("UI540_FinishShutdown();")
            < shutdown.index("unsetVideoMode();"))
    ui540 = (GUI / "ui_540p.c").read_text()
    assert "FALLBACK_ARMING" in ui540
    assert "LWP_JoinThread(watchdog_thread, NULL);" in extract_function(ui540, "void UI540_WaitDisarmed(")
    assert "if(atomic_load(&shutdown_disarmed)) return;" in extract_function(ui540, "void UI540_BeginFrame(")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--thread-sanitize", action="store_true")
    parser.add_argument("--benchmark", action="store_true")
    parser.add_argument("--mutations", action="store_true")
    args = parser.parse_args()
    assert not (args.sanitize and args.thread_sanitize)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    check_menu_boundaries()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        for name in ("gccore.h", "ogc/lwp.h", "ogc/semaphore.h"):
            target = path / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(STUBS[name])
        (path / "malloc.h").write_text(
            "#include <stdlib.h>\n"
            "void *artworkTestAlloc(size_t alignment, size_t size);\n"
            "void artworkTestFree(void *ptr);\n"
            "#define memalign artworkTestAlloc\n#define free artworkTestFree\n")
        command = shlex.split(os.environ.get("CC", "cc")) + [
            "-std=gnu11", "-D_DEFAULT_SOURCE", "-DUI_ASSETS_HOST_BUILD",
            "-DUI_ASSETS_HOST_THREADS", "-Wall", "-Wextra", "-Werror", "-g", "-O1",
            "-I" + str(path), "-I" + str(GUI)]
        if args.sanitize or args.thread_sanitize:
            command += ["-fsanitize=" + ("thread" if args.thread_sanitize else "address,undefined"),
                        "-fno-omit-frame-pointer", "-fno-sanitize-recover=all"]
            if os.uname().sysname == "Linux":
                command += ["-fno-pie", "-no-pie"]
        def compile_cache(cache):
            subprocess.run(command + [str(HERE / "test_artwork_reader.c"), str(cache),
                           str(GUI / "ui_artwork_reader.c"), "-pthread", "-lz",
                           "-o", str(path / "reader")], check=True)

        compile_cache(GUI / "ui_assets.c")
        subprocess.run([str(path / "reader")] + (["benchmark"] if args.benchmark else []),
                       check=True, timeout=30)
        subprocess.run(command + ["-DUI_ASSETS_HOST_REQUIRE_SYNC",
                       str(HERE / "test_artwork_reader.c"), str(GUI / "ui_assets.c"),
                       str(GUI / "ui_artwork_reader.c"), "-pthread", "-lz",
                       "-o", str(path / "reader_sr")], check=True)
        subprocess.run([str(path / "reader_sr")], check=True, timeout=30)
        # Run real ui_540p.c watchdog/disarm/recovery/keep-CAS interleaving tests
        # under the exact same plain / ASan+UBSan / TSan flags.
        ui540_src = (GUI / "ui_540p.c").read_text()
        for inc in ('#include <gccore.h>', '#include <ogc/lwp_watchdog.h>', '#include "swiss.h"',
                    '#include "video.h"', '#include "input.h"', '#include "util.h"',
                    '#include "IPLFontWrite.h"'):
            ui540_src = ui540_src.replace(inc, f"/* stubbed: {inc} */")
        ui540_src = ui540_src.replace(
            "\t\t\twatchdog_commit_lock();",
            "\t\t\twatchdog_commit_lock_hook();\n\t\t\twatchdog_commit_lock();",
            1,
        )
        keep_marker = "\t\t\telse if((held & BUTTON_A) && atomic_load(&state) == TRIAL) {\n"
        assert keep_marker in ui540_src
        ui540_src = ui540_src.replace(
            keep_marker,
            keep_marker + "\t\t\t\tkeep_race_hook();\n",
            1,
        )
        (path / "ui_540p_sut.c").write_text(ui540_src)
        (path / "test_ui_540p_wd.c").write_text(UI540_TEST_SRC)
        wd_cmd = [a for a in command if not a.startswith("-DUI_ASSETS_")] + [
            "-I" + str(path), str(path / "test_ui_540p_wd.c"), "-pthread",
            "-o", str(path / "ui_540p_wd")]
        subprocess.run(wd_cmd, check=True)
        subprocess.run([str(path / "ui_540p_wd")], check=True, timeout=30)
        if args.mutations:
            cas_line = "if(atomic_compare_exchange_strong(&state, &expected, KEPT))"
            assert cas_line in ui540_src
            mutant_src = ui540_src.replace(
                cas_line,
                "(void)expected; atomic_store(&state, KEPT); if(true)",
                1,
            )
            (path / "ui_540p_sut.c").write_text(mutant_src)
            subprocess.run(wd_cmd, check=True)
            res = subprocess.run([str(path / "ui_540p_wd")], capture_output=True, text=True, timeout=30)
            assert res.returncode != 0, "vulnerable unconditional KEPT store mutant unexpectedly passed"
            print("unconditional KEPT store mutant: rejected")
        if args.mutations:
            original = (GUI / "ui_assets.c").read_text()
            for marker in ("static void cacheRequestWindow(", "static void cacheCancel("):
                function = extract_function(original, marker)
                assert "\tUIArtworkReader_Stop();\n" in function
                changed = function.replace("\tUIArtworkReader_Stop();\n", "", 1)
                mutant = path / "mutant.c"
                mutant.write_text(original.replace(function, changed, 1))
                compile_cache(mutant)
                result = subprocess.run([str(path / "reader")], capture_output=True, timeout=15)
                assert result.returncode != 0, marker + " survived without its drain barrier"
                print(marker + " missing drain: rejected", flush=True)
            mutant = path / "mutant.c"
            assert "c->src.threadSafe &&" in original
            mutant.write_text(original.replace("c->src.threadSafe &&", "", 1))
            compile_cache(mutant)
            result = subprocess.run([str(path / "reader")], capture_output=True, timeout=15)
            assert result.returncode != 0, "unsafe device threading survived"
            print("unsafe source offload: rejected", flush=True)


if __name__ == "__main__":
    main()
