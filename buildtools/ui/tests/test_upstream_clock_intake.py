#!/usr/bin/env python3
"""Exercise the environment publisher and Sync Clock setup paths."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]


def function(source, marker):
    start = source.index(marker)
    opening = source.index("{", start)
    depth = 0
    for index in range(opening, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return source[start:index + 1]
    raise AssertionError(marker)


class ClockIntake(unittest.TestCase):
    def test_network_sync_only_persists_a_representable_accepted_time(self):
        source = (ROOT / "cube/swiss/source/gui/time_sync.c").read_text()
        setter = "\n".join(function(source, marker) for marker in (
            "static bool time_sync_read_rtc(", "static void time_sync_save_bias(",
            "bool time_sync_write_local(", "static void time_sync_set(void)"))
        driver = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <time.h>
typedef uint32_t u32;
#define DIFF_SEC_1970_2000 946684800U
#define GIT_TIMESTAMP buildSeconds
#define TIME_SYNC_STEPPING 2
#define print_debug(...) ((void)0)
static int64_t buildSeconds, reply;
static int32_t zoneOffset, timeSyncOffset;
static int timeSyncServer, timeSyncState, setError, attempts, rtcReads, writes;
static bool timeSyncClosed, timeSyncOffsetKnown, rtcBusy;
static struct { bool ntpSync; } swissSettings = { true };
static char timeSyncZone[] = "test";
static struct timespec applied;
static u32 bias;
static bool time_sync_ask(int server, int64_t *utc)
{ (void)server; *utc = reply; return true; }
static bool UITimeSync_KeepsOffset(const char *zone) { (void)zone; return false; }
static int32_t UITimeSync_KeptOffset(time_t now, int64_t utc)
{ (void)now; (void)utc; return 0; }
static bool UITimeSync_ZoneOffset(const char *zone, int64_t utc, int32_t *east)
{ (void)zone; (void)utc; *east = zoneOffset; return true; }
static u32 IRQ_Disable(void) { return 0; }
static void IRQ_Restore(u32 level) { (void)level; }
#define clock_gettime(id, ts) (*(ts) = (struct timespec){0}, 0)
#define clock_settime(id, ts) (++attempts, applied = *(ts), setError)
static bool __SYS_GetRTC(u32 *rtc) { ++rtcReads; *rtc = 99; return !rtcBusy; }
static void usleep(int duration) { (void)duration; }
static void SYS_SetCounterBias(u32 value) { ++writes; bias = value; }
static bool __SYS_SyncSram(void) { return true; }
/* NETWORK CLOCK SETTER */
static void check(int64_t utcSeconds, int32_t east, int expectedAttempts, bool persist)
{
    attempts = writes = rtcReads = 0;
    timeSyncState = 0;
    timeSyncOffsetKnown = false;
    timeSyncOffset = INT32_MIN;
    reply = utcSeconds * 1000000 + 123456;
    zoneOffset = east;
    time_sync_set();
    assert(attempts == expectedAttempts && writes == persist && rtcReads == persist);
    assert(timeSyncOffsetKnown == persist);
    assert(timeSyncOffset == (persist ? east : INT32_MIN));
    if (persist) {
        assert(applied.tv_sec == utcSeconds + east && applied.tv_nsec == 123456000);
        assert(bias + 99U == (u32)(utcSeconds + east - DIFF_SEC_1970_2000));
    }
}
int main(void)
{
    buildSeconds = 1750000000;
    check(buildSeconds - 1, 3600, 0, false);
    check(buildSeconds, -3600, 1, true);
    setError = -1;
    check(buildSeconds, 0, 1, false);
    setError = 0;
    timeSyncClosed = true;
    check(buildSeconds + 1, 0, 0, false);
    timeSyncClosed = false;
    swissSettings.ntpSync = false;
    check(buildSeconds + 1, 0, 0, false);
    swissSettings.ntpSync = true;
    buildSeconds = 0;
    const int64_t first = DIFF_SEC_1970_2000, last = first + UINT32_MAX;
    check(first, -1, 0, false);
    check(first + 1, -1, 1, true);
    check(last - 1, 1, 1, true);
    check(last, 1, 0, false);
    attempts = rtcReads = writes = 0;
    assert(!time_sync_write_local(first - 1) && !time_sync_write_local(last + 1));
    assert(!attempts && !rtcReads && !writes);
    rtcBusy = true;
    assert(!time_sync_write_local(first) && rtcReads == 50 && !attempts && !writes);
    rtcBusy = false;
    setError = -1;
    assert(!time_sync_write_local(first) && attempts == 1 && !writes);
    setError = 0;
    assert(time_sync_write_local(first) && writes == 1 && bias + 99U == 0);
    assert(time_sync_write_local(last) && writes == 2 && bias + 99U == UINT32_MAX);
}
'''
        with tempfile.TemporaryDirectory(prefix="indigo-clock-write-") as directory:
            path = Path(directory)
            (path / "write.c").write_text(driver.replace("/* NETWORK CLOCK SETTER */", setter))
            command = shlex.split(os.environ.get("CC", "cc"))
            subprocess.run(command + ["-std=c11", "-Wall", "-Wextra", "-Werror",
                           str(path / "write.c"), "-o", str(path / "write")], check=True)
            subprocess.run([str(path / "write")], check=True)

    def test_manual_editor_applies_only_changed_valid_input(self):
        gui = ROOT / "cube/swiss/source/gui"
        editor = function((gui / "settings.c").read_text(), "static void settingsEditClock(")
        driver = r'''
#include <assert.h>
#include <string.h>
#include "ui_time_sync.h"
enum { ENTRYMODE_DATE = 32, ENTRYMODE_TIME = 64, D_WARN };
typedef int uiDrawObj_t;
static const char *input;
static bool dateMode, writable;
static int waits, writes, warnings;
static int64_t applied;
static uiDrawObj_t dialog;
/* Re-read at confirmation. The date case keeps 00:01:01. */
#define time(unused) INT64_C(946684861)
static void time_sync_wait(void) { ++waits; }
static void settingsClockText(bool date, char *buf, size_t size)
{ assert(size >= 11 && date == dateMode); strcpy(buf, date ? "2000-01-01" : "00:01:00"); }
static void DrawGetTextEntry(int mode, const char *label, char *buf, int length)
{
    assert(label && mode == (dateMode ? ENTRYMODE_DATE : ENTRYMODE_TIME));
    assert(length == (dateMode ? 10 : 8));
    if(input) strcpy(buf, input);
}
static bool time_sync_write_local(int64_t local) { ++writes; applied = local; return writable; }
static uiDrawObj_t *DrawMessageBox(int kind, const char *msg)
{ assert(kind == D_WARN && msg); return &dialog; }
static uiDrawObj_t *DrawPublish(uiDrawObj_t *box) { return box; }
static void wait_press_A(void) { ++warnings; }
static void DrawDispose(uiDrawObj_t *box) { assert(box == &dialog); }
/* EDITOR */
int main(void)
{
    dateMode = writable = true;
    settingsEditClock(true);
    input = "2000-01-01"; settingsEditClock(true);
    assert(writes == 0 && warnings == 0);
    input = "2000-02-30"; settingsEditClock(true);
    assert(writes == 0 && warnings == 1);
    input = "2000-01-02"; settingsEditClock(true);
    assert(writes == 1 && applied == 946684861 + 86400 && warnings == 1);
    dateMode = false;
    input = "03:00:00"; settingsEditClock(false);
    assert(writes == 2 && applied == 946684800 + 3 * 3600 && warnings == 1);
    writable = false; settingsEditClock(false);
    assert(writes == 3 && warnings == 2 && waits == 6);
}
'''
        with tempfile.TemporaryDirectory(prefix="indigo-manual-clock-") as directory:
            path = Path(directory)
            (path / "editor.c").write_text(driver.replace("/* EDITOR */", editor))
            command = shlex.split(os.environ.get("CC", "cc"))
            subprocess.run(command + ["-std=c11", "-Wall", "-Wextra", "-Werror",
                           "-I", str(gui), "-I", str(gui.parent.parent / "include"),
                           str(path / "editor.c"), str(gui / "ui_time_sync.c"),
                           str(Path(__file__).with_name("tzdata_host.c")),
                           "-o", str(path / "editor")], check=True)
            subprocess.run([str(path / "editor")], check=True)

    def test_real_environment_publisher_holds_lock(self):
        source = (ROOT / "cube/swiss/source/config/config.c").read_text()
        publisher = function(source, "void config_update_environ()")
        driver = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#define AVE_N_DOL_COMPAT 0
#define CMPV_DOL_COMPAT 2
#define GCDIGITAL_COMPAT 3
#define GCVIDEO_COMPAT 4
#define AVE_RVL_COMPAT 5
#define USBGECKO_MEMCARD_SLOT_A 1
#define EXI_SPEED16MHZ 4
#define EXI_SPEED32MHZ 5
#define MONO_SOUND 0
#define STEREO_SOUND 1
#define DTS_SOUND 4
#define CODESET 0
#define in_range(v,a,b) ((v)>=(a)&&(v)<=(b))
static struct {
 int aveCompat,sramSound,sramLanguage,enableUSBGecko,waitForUSBGecko,w5500Speed;
 bool rt4kOptim,disableRecalibration,disableRumble;
} swissSettings;
static char txtbuffer[256];
static const char *aveCompatStr[]={"AVE N-DOL","AVE P-DOL","CMPV-DOL","GCDigital","GCVideo","AVE-RVL"};
static const char *sramSoundEnvStr[]={"MONO","STEREO","SURROUND","DPL2","DTS"};
static const char *sramLanguageEnvStr[]={"en","fr"};
static int lockDepth,locks,unlocks,operations;
static const char *expectedSound, *expectedW5500;
static void __env_lock(void *unused) {
 (void)unused; assert(lockDepth==0);lockDepth++;locks++;
}
static void __env_unlock(void *unused) {
 (void)unused;assert(lockDepth==1);lockDepth--;unlocks++;
}
static int setenv(const char *key,const char *value,int replace) {
 assert(lockDepth==1&&replace==1&&key&&value);
 if(!strcmp(key,"W5500_SPEED_MHZ"))assert(!strcmp(value,expectedW5500));
 if(!strcmp(key,"AUDIO_SOUND_MODE"))assert(!strcmp(value,expectedSound));
 operations++;return 0;
}
static int unsetenv(const char *key) {
 assert(lockDepth==1&&key);operations++;return 0;
}
static int putenv(char *value) {
 assert(lockDepth==1&&value);operations++;return 0;
}
static const char *nl_langinfo(int item) {(void)item;return "UTF-8";}
static void __PADDisableRecalibration(bool v) {(void)v;assert(lockDepth==1);}
static void __PADDisableRumble(bool v) {(void)v;assert(lockDepth==1);}
/* ENVIRONMENT PUBLISHER */
int main(void) {
 swissSettings.aveCompat=AVE_N_DOL_COMPAT;
 swissSettings.sramSound=DTS_SOUND;
 swissSettings.w5500Speed=EXI_SPEED16MHZ;
 expectedSound="STEREO"; expectedW5500="16";
 config_update_environ();
 swissSettings.aveCompat=GCVIDEO_COMPAT;
 swissSettings.sramSound=DTS_SOUND;
 swissSettings.w5500Speed=EXI_SPEED32MHZ;
 swissSettings.enableUSBGecko=2;swissSettings.rt4kOptim=true;
 expectedSound="DTS"; expectedW5500="32";
 config_update_environ();
 swissSettings.aveCompat=AVE_RVL_COMPAT;
 swissSettings.sramSound=DTS_SOUND;
 expectedSound="STEREO"; expectedW5500="32";
 config_update_environ();
 assert(locks==3&&unlocks==3&&lockDepth==0&&operations==24);
 puts("environment publication: complete lock scope across compatible and clamped settings branches");
}
'''
        driver = driver.replace("/* ENVIRONMENT PUBLISHER */", publisher)
        with tempfile.TemporaryDirectory(prefix="indigo-clock-intake-") as directory:
            path = Path(directory)
            (path / "clock.c").write_text(driver)
            command = shlex.split(os.environ.get("CC", "cc"))
            subprocess.run(command + ["-std=c11", "-Wall", "-Wextra", "-Werror",
                           str(path / "clock.c"), "-o", str(path / "clock")], check=True)
            subprocess.run([str(path / "clock")], check=True)

    def test_clock_mode_changes_quietly_and_zone_edits_use_the_resolver(self):
        gui = ROOT / "cube/swiss/source/gui"
        source = (gui / "settings.c").read_text()
        toggle = function(source, "void settings_toggle(")
        start = toggle.index("case SET_NTP_SYNC:")
        end = toggle.index("case SET_FSP_HOSTIP:", start)
        clock_arms = toggle[start:end]
        driver = r'''
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "ui_time_sync.h"

enum { SET_NTP_SYNC, SET_NTP_HOSTIP, SET_TIME_ZONE };
enum { ENTRYMODE_ALPHA = 1, ENTRYMODE_NUMERIC = 2, ENTRYMODE_IP = 4, D_WARN };
typedef int uiDrawObj_t;
static struct { bool ntpSync; char timeZone[64], ntpHostIp[16]; } swissSettings;
static const char *entered;
static int edits, warnings;
static uiDrawObj_t dialog;

static void DrawGetTextEntry(int mode, const char *label, void *text, int size)
{
    assert(label && mode == (ENTRYMODE_NUMERIC | ENTRYMODE_ALPHA));
    assert(size == (int)sizeof(swissSettings.timeZone) - 1);
    ++edits;
    if(entered != NULL) {
        assert(strlen(entered) <= (size_t)size);
        strcpy(text, entered);
    }
}
static uiDrawObj_t *DrawMessageBox(int kind, const char *text)
{
    assert(kind == D_WARN && text);
    return &dialog;
}
static uiDrawObj_t *DrawPublish(uiDrawObj_t *box) { return box; }
static void wait_press_A(void) { ++warnings; }
static void DrawDispose(uiDrawObj_t *box) { assert(box == &dialog); }

/* TIME ZONE EDITOR */
static void change(int option)
{
    switch(option) {
        /* CLOCK ARMS */
    }
}

int main(void)
{
    const struct {
        int option;
        bool wasOn;
        const char *zone, *entry;
        bool nowOn;
        const char *expectedZone;
        int expectedEdits, expectedWarnings;
    } cases[] = {
        {SET_NTP_SYNC, false, "", "America/Denver", true, "", 0, 0},
        {SET_NTP_SYNC, true, "America/Denver", NULL, false, "America/Denver", 0, 0},
        {SET_NTP_SYNC, false, "Europe/London", NULL, true, "Europe/London", 0, 0},
        {SET_NTP_SYNC, false, "Etc/Unknown", "Asia/Kolkata", true, "Etc/Unknown", 0, 0},
        {SET_NTP_SYNC, false, "Etc/Unknown", NULL, true, "Etc/Unknown", 0, 0},
        {SET_NTP_SYNC, false, "", NULL, true, "", 0, 0},
        {SET_NTP_SYNC, true, "", NULL, false, "", 0, 0},
        {SET_TIME_ZONE, true, "America/Denver", "America/No_Such_City", true, "America/Denver", 1, 1},
        {SET_TIME_ZONE, true, "America/Denver", "MST7MDT,M3.2.0,M11.1.0", true, "MST7MDT,M3.2.0,M11.1.0", 1, 0},
        {SET_TIME_ZONE, true, "America/Denver", "", true, "", 1, 0},
        {SET_TIME_ZONE, true, "Unknown saved value", NULL, true, "Unknown saved value", 1, 0},
    };
    for(size_t i = 0; i < sizeof(cases) / sizeof(cases[0]); ++i) {
        strcpy(swissSettings.timeZone, cases[i].zone);
        swissSettings.ntpSync = cases[i].wasOn;
        entered = cases[i].entry;
        edits = warnings = 0;
        change(cases[i].option);
        assert(edits == cases[i].expectedEdits);
        assert(warnings == cases[i].expectedWarnings);
        assert(swissSettings.ntpSync == cases[i].nowOn);
        assert(strcmp(swissSettings.timeZone, cases[i].expectedZone) == 0);
    }
    puts("Sync Clock setup: 11 settings transitions passed");
}
'''
        driver = driver.replace("/* TIME ZONE EDITOR */", function(source, "static void settingsEditTimeZone("))
        driver = driver.replace("/* CLOCK ARMS */", clock_arms)
        with tempfile.TemporaryDirectory(prefix="indigo-clock-setup-") as directory:
            path = Path(directory)
            (path / "clock-setup.c").write_text(driver)
            command = shlex.split(os.environ.get("CC", "cc"))
            subprocess.run(command + ["-std=c11", "-Wall", "-Wextra", "-Werror",
                           "-I", str(gui), "-I", str(gui.parent.parent / "include"),
                           str(path / "clock-setup.c"), str(gui / "ui_time_sync.c"),
                           str(Path(__file__).with_name("tzdata_host.c")),
                           "-o", str(path / "clock-setup")], check=True)
            subprocess.run([str(path / "clock-setup")], check=True)


    def test_startup_environ_clears_inherited_tz_and_refreshes_timebase(self):
        source = (ROOT / "cube/swiss/source/config/config.c").read_text()
        initializer = function(source, "void config_init_environ()")
        driver = r'''
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#define AVE_N_DOL_COMPAT 0
#define CMPV_DOL_COMPAT 2
#define GCVIDEO_COMPAT 4
#define AVE_COMPAT_MAX 6
#define MONO_SOUND 0
#define STEREO_SOUND 1
#define DTS_SOUND 4
#define SRAM_SOUND_MAX 5
#define SRAM_LANGUAGE_MAX 2
#define USBGECKO_MEMCARD_SLOT_A 1
#define EXI_SPEED16MHZ 4
#define EXI_SPEED32MHZ 5
#define CODESET 0
#define in_range(v,a,b) ((v)>=(a)&&(v)<=(b))
static struct {
 int aveCompat,sramSound,sramLanguage,enableUSBGecko,waitForUSBGecko,w5500Speed;
 bool cubebootInvoked,hasFlippyDrive,rt4kOptim;
} swissSettings;
static char txtbuffer[256];
static const char *aveCompatStr[]={"AVE N-DOL","AVE P-DOL","CMPV-DOL","GCDigital","GCVideo","AVE-RVL"};
static const char *sramSoundEnvStr[]={"MONO","STEREO","SURROUND","DPL2","DTS"};
static const char *sramLanguageEnvStr[]={"en","fr"};
static int tzsets,inits;
static const char *nl_langinfo(int item) {(void)item;return "UTF-8";}
static char *strchrnul_stub(const char *s, int c) {
 const char *p = strchr(s, c);
 return (char *)(p ? p : s + strlen(s));
}
#define strchrnul strchrnul_stub
static void tzset(void) { tzsets++; }
static void __SYS_InitTime(void) { assert(getenv("TZ")==NULL); inits++; }
/* ENVIRON INITIALIZER */
int main(void) {
 unsetenv("TZ");
 unsetenv("AVE");
 unsetenv("AUDIO_SOUND_MODE");
 unsetenv("W5500_SPEED_MHZ");
 swissSettings.aveCompat=GCVIDEO_COMPAT;
 config_init_environ();
 assert(tzsets==0&&inits==0);
 setenv("TZ","EST5EDT,M3.2.0,M11.1.0",1);
 setenv("AUDIO_SOUND_MODE","DPL2",1);
 setenv("W5500_SPEED_MHZ","16",1);
 config_init_environ();
 assert(getenv("TZ")==NULL&&tzsets==1&&inits==1);
 assert(swissSettings.sramSound==3&&swissSettings.w5500Speed==EXI_SPEED16MHZ);
 setenv("AUDIO_SOUND_MODE","DTS",1);
 setenv("AVE","GCVideo",1);
 setenv("W5500_SPEED_MHZ","32",1);
 config_init_environ();
 assert(swissSettings.sramSound==DTS_SOUND&&swissSettings.w5500Speed==EXI_SPEED32MHZ);
 setenv("AVE","AVE N-DOL",1);
 config_init_environ();
 assert(swissSettings.sramSound==STEREO_SOUND);
 /* Malformed, empty, zero, and overflowing W5500_SPEED_MHZ values fall back to 32MHz. */
 const char *bad[] = {"", "0", "-16", "16junk", "99999999999999999999999", "abc"};
 for (size_t i = 0; i < sizeof(bad)/sizeof(bad[0]); i++) {
  swissSettings.w5500Speed = EXI_SPEED16MHZ;
  setenv("W5500_SPEED_MHZ", bad[i], 1);
  config_init_environ();
  assert(swissSettings.w5500Speed == EXI_SPEED32MHZ);
 }
 puts("startup environment: inherited TZ cleared, DTS clamped on incompatible AVE, W5500_SPEED_MHZ validated");
}
'''
        driver = driver.replace("/* ENVIRON INITIALIZER */", initializer)
        with tempfile.TemporaryDirectory(prefix="indigo-clock-init-") as directory:
            path = Path(directory)
            (path / "init.c").write_text(driver)
            command = shlex.split(os.environ.get("CC", "cc"))
            subprocess.run(command + ["-std=c11", "-D_XOPEN_SOURCE=700", "-Wall", "-Wextra", "-Werror",
                           str(path / "init.c"), "-o", str(path / "init")], check=True)
            subprocess.run([str(path / "init")], check=True)

    def test_loading_progress_updates_atomically_across_threads(self):
        source = (ROOT / "cube/swiss/source/gui/FrameBufferMagic.c").read_text()
        typedef_block = source[source.index("typedef struct drawProgressEvent"):source.index("} drawProgressEvent_t;") + len("} drawProgressEvent_t;")]
        updater = function(source, "void DrawUpdateProgressLoading(")
        self.assertIn("atomic_int speed;", typedef_block)
        self.assertIn("atomic_fetch_add(&data->speed, increment);", updater)
        driver = r'''
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdio.h>
typedef struct uiDrawObj { void *data; } uiDrawObj_t;
/* PROGRESS TYPEDEF */
/* PROGRESS UPDATER */
static void *worker(void *arg) {
 uiDrawObj_t *evt = arg;
 for (int i = 0; i < 20000; ++i) {
  DrawUpdateProgressLoading(evt, +1);
  DrawUpdateProgressLoading(evt, -1);
 }
 DrawUpdateProgressLoading(evt, +3);
 return NULL;
}
int main(void) {
 drawProgressEvent_t state = {0};
 uiDrawObj_t evt = { .data = &state };
 pthread_t threads[4];
 for (int i = 0; i < 4; ++i) assert(pthread_create(&threads[i], NULL, worker, &evt) == 0);
 for (int i = 0; i < 4; ++i) assert(pthread_join(threads[i], NULL) == 0);
 assert(atomic_load(&state.speed) == 12);
 puts("loading progress: concurrent atomic increments preserved exact count");
}
'''
        driver = driver.replace("/* PROGRESS TYPEDEF */", typedef_block).replace("/* PROGRESS UPDATER */", updater)
        with tempfile.TemporaryDirectory(prefix="indigo-progress-atomic-") as directory:
            path = Path(directory)
            (path / "atomic.c").write_text(driver)
            command = shlex.split(os.environ.get("CC", "cc"))
            subprocess.run(command + ["-std=c11", "-O2", "-pthread", "-Wall", "-Wextra", "-Werror",
                           str(path / "atomic.c"), "-o", str(path / "atomic")], check=True)
            subprocess.run([str(path / "atomic")], check=True)

if __name__ == "__main__":
    unittest.main()
