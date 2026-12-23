#include "ui_540p.h"

#if UI_EXPERIMENTAL_540P
#include <gccore.h>
#include <ogc/lwp_watchdog.h>
#include <stdatomic.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#include "swiss.h"
#include "video.h"
#include "input.h"
#include "util.h"
#include "IPLFontWrite.h"
#include "ui_540p_layout.h"

#define LIST_CAPACITY (512u * 1024u)
static uint8_t list[LIST_CAPACITY + 64] ATTRIBUTE_ALIGN(32);
static char watchdog_stack[16384] ATTRIBUTE_ALIGN(8);
static lwp_t watchdog_thread = LWP_THREAD_NULL;
static _Atomic uint32_t state, started_ms, fallback_ms;
static _Atomic bool shutdown_disarmed;
static atomic_flag watchdog_commit = ATOMIC_FLAG_INIT;
static bool active, recording, trial_mode, watchdog_started;
static GXRModeObj high_mode;
static ui540Stats_t stats;
static uint64_t previous_frame, work_total, period_total;
enum { OFF, REQUESTED, TRIAL, KEPT, FALLBACK_ARMING, FALLBACK, RETURNED, FAILED, RESETTING };

static void watchdog_commit_lock(void)
{
	while(atomic_flag_test_and_set_explicit(&watchdog_commit, memory_order_acquire))
		usleep(1000);
}

static void watchdog_commit_unlock(void)
{
	atomic_flag_clear_explicit(&watchdog_commit, memory_order_release);
}

static uint32_t now_ms(void) { return (uint32_t)ticks_to_millisecs(gettime()); }

void *UI540_VideoMode(void)
{
	if(high_mode.viTVMode != UI540_TVMODE) {
		high_mode = TVNtsc480Prog;
		high_mode.viTVMode = UI540_TVMODE;
		high_mode.fbWidth = high_mode.viWidth = UI540_WIDTH;
		high_mode.efbHeight = high_mode.xfbHeight = high_mode.viHeight = UI540_HEIGHT;
		high_mode.viXOrigin = high_mode.viYOrigin = 0;
	}
	return &high_mode;
}

static void request_fallback(void)
{
	if(atomic_load(&shutdown_disarmed)) return;
	uint32_t current = atomic_load(&state);
	while(current == TRIAL || current == KEPT) {
		if(atomic_compare_exchange_weak(&state, &current, FALLBACK_ARMING)) {
			atomic_store(&fallback_ms, now_ms());
			uint32_t arming = FALLBACK_ARMING;
			if(atomic_load(&shutdown_disarmed))
				atomic_compare_exchange_strong(&state, &arming, RETURNED);
			else
				atomic_compare_exchange_strong(&state, &arming, FALLBACK);
			return;
		}
	}
}

static void *watchdog(void *unused)
{
	(void)unused;
	while(!atomic_load(&shutdown_disarmed)) {
		if(atomic_load(&state) == TRIAL && now_ms() - atomic_load(&started_ms) >= 15000u)
			request_fallback();
		/* If the render thread cannot process a normal-mode request, return
		 * to the boot program. Hard GPU/kernel failures still require reset. */
		if(!atomic_load(&shutdown_disarmed) && atomic_load(&state) == FALLBACK &&
		   now_ms() - atomic_load(&fallback_ms) >= 2000u) {
			watchdog_commit_lock();
			uint32_t expected = FALLBACK;
			bool commit = !atomic_load(&shutdown_disarmed) &&
			              atomic_compare_exchange_strong(&state, &expected, RESETTING);
			watchdog_commit_unlock();
			if(commit) {
				SYS_ResetSystem(SYS_HOTRESET, 0, false);
				break;
			}
		}
		usleep(10000);
	}
	return NULL;
}

static void ensure_watchdog(void)
{
	if(watchdog_started) return;
	DCFlushRange(list, sizeof(list));
	if(LWP_CreateThread(&watchdog_thread, watchdog, NULL, watchdog_stack,
		sizeof(watchdog_stack), 70) == 0) {
		watchdog_started = true;
	}
}

void UI540_Request(int argc, char **argv)
{
	bool arg_request = false;
	trial_mode = false;
	for(int i = 1; i < argc; i++) {
		if(!strcmp(argv[i], "Experimental540p=No")) {
			if(swissSettings.uiVMode == 9) swissSettings.uiVMode = 0;
			if(UI540_Active()) request_fallback();
			return;
		}
		if(!strcmp(argv[i], "Experimental540p=Trial")) {
			trial_mode = true;
			arg_request = true;
		}
		if(!strcmp(argv[i], "Experimental540p=Yes")) {
			arg_request = true;
		}
	}
	if(!arg_request) return;
	if(!getRawDTVStatus()) {
		print_debug("Experimental 540p: digital progressive output required\n");
		return;
	}
	state = REQUESTED;
}

bool UI540_Active(void)
{
	const GXRModeObj *m = getVideoMode();
	return m != NULL && m->viTVMode == UI540_TVMODE && m->fbWidth == UI540_WIDTH &&
		m->xfbHeight == UI540_HEIGHT;
}

bool UI540_Recording(void) { return recording; }
bool UI540_Steady(void) { return state == KEPT && UI540_Active(); }

void UI540_BeginFrame(void)
{
	GX_SetCurrentGXThread();
	if(atomic_load(&shutdown_disarmed)) return;
	if(state == REQUESTED) {
		/* The renderer owns watchdog startup for requested and saved modes. */
		ensure_watchdog();
		if(!watchdog_started) { atomic_store(&state, FAILED); return; }
		UI540_VideoMode();
		setVideoMode(&high_mode);
		GX_SetCurrentGXThread();
		active = UI540_Active();
		if(!active) { atomic_store(&state, FAILED); return; }
		atomic_store(&started_ms, now_ms());
		atomic_store(&state, trial_mode ? TRIAL : KEPT);
		memset(&stats, 0, sizeof(stats));
		previous_frame = work_total = period_total = 0;
		print_debug("Experimental 540p:720x540,800x563 total,%.6fHz;15s trial\n", VIDEO_GetRetraceRate());
	}
	if(!active && UI540_Active()) {
		ensure_watchdog();
		if(!watchdog_started) {
			GXRModeObj *fallback = getVideoModeFromSwissSetting(0);
			if(swissSettings.uiVMode == 9) swissSettings.uiVMode = 0;
			setVideoMode(fallback);
			if(getVideoMode() != fallback) updateVideoMode(fallback);
			GX_SetCurrentGXThread();
			active = false;
			atomic_store(&state, FAILED);
			print_debug("Experimental 540p: watchdog unavailable; returned to normal menu mode\n");
			return;
		}
		atomic_store(&started_ms, now_ms());
		atomic_store(&state, trial_mode ? TRIAL : KEPT);
		active = true;
		memset(&stats, 0, sizeof(stats));
		previous_frame = work_total = period_total = 0;
		print_debug("Swiss Video Mode: NTSC 540p60 (720x540, %.6fHz)\n", VIDEO_GetRetraceRate());
	}
	if(active && !UI540_Active()) {
		watchdog_commit_lock();
		if(atomic_load(&state) != RESETTING) {
			active = false;
			atomic_store(&state, RETURNED);
		}
		watchdog_commit_unlock();
	}
	if(UI540_Active()) {
		u32 held = padsButtonsHeld();
		if((held & BUTTON_L) && (held & BUTTON_R)) {
			if(held & BUTTON_B) {
				if(swissSettings.uiVMode == 9) swissSettings.uiVMode = 0;
				request_fallback();
			}
			else if((held & BUTTON_A) && atomic_load(&state) == TRIAL) {
				uint32_t expected = TRIAL;
				if(atomic_compare_exchange_strong(&state, &expected, KEPT))
					print_debug("Experimental 540p: kept for this RAM session\n");
			}
		}
	}
	if(atomic_load(&state) == FALLBACK) {
		GXRModeObj *fallback = getVideoModeFromSwissSetting(0);
		setVideoMode(fallback);
		GX_SetCurrentGXThread();
		/* Leave the request live for the watchdog if memory pressure
		 * prevents allocating normal buffers. Never run the 480p copy
		 * path against a still-active 540-line framebuffer. */
		if(getVideoMode() != fallback) return;
		watchdog_commit_lock();
		if(atomic_load(&state) != RESETTING) {
			active = false;
			atomic_store(&state, RETURNED);
			print_debug("Experimental 540p: returned to normal menu mode\n");
		}
		watchdog_commit_unlock();
	}
}

void UI540_RecordBegin(void)
{
	DCInvalidateRange(list, LIST_CAPACITY);
	GX_SetMisc(GX_MT_DL_SAVE_CTX, GX_FALSE);
	recording = true;
	GX_BeginDispList(list, LIST_CAPACITY);
}

static void clear_efb(void)
{
	Mtx44 projection;
	Mtx identity;
	GX_SetScissorBoxOffset(0, 0);
	GX_SetViewport(0, 0, UI540_EFB_WIDTH, UI540_EFB_HEIGHT, 1, 1);
	GX_SetScissor(0, 0, UI540_EFB_WIDTH, UI540_EFB_HEIGHT);
	guOrtho(projection, 0, UI540_EFB_HEIGHT, 0, UI540_EFB_WIDTH, 0, 1);
	guMtxIdentity(identity);
	GX_LoadProjectionMtx(projection, GX_ORTHOGRAPHIC);
	GX_LoadPosMtxImm(identity, GX_PNMTX0);
	GX_SetCurrentMtx(GX_PNMTX0);
	GX_SetZMode(GX_TRUE, GX_ALWAYS, GX_TRUE);
	GX_SetColorUpdate(GX_TRUE);
	GX_SetAlphaCompare(GX_ALWAYS, 0, GX_AOP_AND, GX_ALWAYS, 0);
	GX_SetBlendMode(GX_BM_NONE, GX_BL_ONE, GX_BL_ZERO, GX_LO_COPY);
	GX_SetCullMode(GX_CULL_NONE);
	GX_SetNumChans(1);
	GX_SetChanCtrl(GX_COLOR0A0, GX_DISABLE, GX_SRC_REG, GX_SRC_VTX, GX_LIGHTNULL, GX_DF_NONE, GX_AF_NONE);
	GX_SetNumTexGens(0);
	GX_SetNumIndStages(0);
	GX_SetNumTevStages(1);
	GX_SetTevOrder(GX_TEVSTAGE0, GX_TEXCOORDNULL, GX_TEXMAP_NULL, GX_COLOR0A0);
	GX_SetTevOp(GX_TEVSTAGE0, GX_PASSCLR);
	GX_ClearVtxDesc();
	GX_SetVtxDesc(GX_VA_POS, GX_DIRECT);
	GX_SetVtxDesc(GX_VA_CLR0, GX_DIRECT);
	GX_SetVtxAttrFmt(GX_VTXFMT0, GX_VA_POS, GX_POS_XYZ, GX_F32, 0);
	GX_SetVtxAttrFmt(GX_VTXFMT0, GX_VA_CLR0, GX_CLR_RGBA, GX_RGBA8, 0);
	GX_Begin(GX_QUADS, GX_VTXFMT0, 4);
	GX_Position3f32(0, 0, 0); GX_Color4u8(0, 0, 0, 255);
	GX_Position3f32(UI540_EFB_WIDTH, 0, 0); GX_Color4u8(0, 0, 0, 255);
	GX_Position3f32(UI540_EFB_WIDTH, UI540_EFB_HEIGHT, 0); GX_Color4u8(0, 0, 0, 255);
	GX_Position3f32(0, UI540_EFB_HEIGHT, 0); GX_Color4u8(0, 0, 0, 255);
	GX_End();
}

bool UI540_Present(void *framebuffer)
{
	u32 bytes = GX_EndDispList();
	recording = false;
	if(!bytes || bytes > LIST_CAPACITY || bytes % 32) {
		request_fallback();
		print_debug("Experimental 540p: frame-list capacity exceeded\n");
		return false;
	}
	if(bytes > stats.list_bytes_max) stats.list_bytes_max = bytes;
	for(unsigned i = 0; i < 4; i++) {
		ui540Tile_t t = UI540_Tile(i);
		unsigned left = t.x > 16 ? t.x - 16 : 0, top = t.y > 2 ? t.y - 2 : 0;
		unsigned right = t.x + t.width + 16, bottom = t.y + t.height + 2;
		if(right > UI540_WIDTH) right = UI540_WIDTH;
		if(bottom > UI540_HEIGHT) bottom = UI540_HEIGHT;
		clear_efb();
		GX_SetViewport(0, 0, UI540_WIDTH, UI540_HEIGHT, 0, 1);
		GX_SetScissorBoxOffset((int)t.x - 16, (int)t.y - 2);
		GX_SetScissor(left, top, right - left, bottom - top);
		GX_CallDispList(list, bytes);
		GX_SetZMode(GX_TRUE, GX_ALWAYS, GX_TRUE);
		GX_SetColorUpdate(GX_TRUE);
		GX_SetDispCopyYScale(1);
		GX_SetDispCopySrc(16, 2, t.width, t.height);
		GX_SetDispCopyDst(UI540_WIDTH, UI540_HEIGHT);
		GX_CopyDisp((uint8_t *)framebuffer + (t.y * UI540_WIDTH + t.x) * 2, GX_TRUE);
	}
	GX_SetScissorBoxOffset(0, 0);
	return true;
}

void UI540_EndFrame(uint64_t started)
{
	uint64_t now = gettime();
	u32 work = (u32)ticks_to_microsecs(diff_ticks(started, now));
	if(previous_frame) period_total += ticks_to_microsecs(diff_ticks(previous_frame, now));
	previous_frame = now;
	stats.frames++;
	work_total += work;
	stats.work_mean_us = work_total / stats.frames;
	if(work > stats.work_max_us) stats.work_max_us = work;
	if(work > 16682u) stats.over_budget++;
	if(stats.frames > 1) stats.frame_period_mean_us = period_total / (stats.frames - 1);
}

void UI540_DrawStatus(void)
{
	if(state != TRIAL) return;
	drawStringMedium(320, 464, "540p trial: L+R+A keep / L+R+B return", 0.48f,
		ALIGN_CENTER, (GXColor){230, 228, 244, 255});
}

void UI540_Stats(void *out)
{
	ui540Stats_t copy = stats;
	copy.state = state;
	copy.width = getVideoMode()->fbWidth;
	copy.height = getVideoMode()->xfbHeight;
	*(ui540Stats_t *)out = copy;
}

void UI540_Leave(void)
{
	uint32_t start = now_ms();
	request_fallback();
	while(state == FALLBACK && now_ms() - start < 1500u) usleep(1000);
}

/* Mark shutdown in progress while holding _videomutex so UI540_BeginFrame()
 * cannot start the watchdog or resurrect TRIAL/FALLBACK afterwards. */
void UI540_Disarm(void)
{
	watchdog_commit_lock();
	atomic_store(&shutdown_disarmed, true);
	uint32_t cur = atomic_load(&state);
	while(cur != RESETTING && !atomic_compare_exchange_weak(&state, &cur, RETURNED))
		;
	watchdog_commit_unlock();
}

/* Called by DrawShutdown() immediately after releasing _videomutex so the
 * watchdog thread is joined before teardown or DOL handoff proceeds. */
void UI540_WaitDisarmed(void)
{
	if(watchdog_started && watchdog_thread != LWP_THREAD_NULL) {
		LWP_JoinThread(watchdog_thread, NULL);
		watchdog_thread = LWP_THREAD_NULL;
		watchdog_started = false;
	}
}

/* Called by DrawShutdown() after video_thread has joined, artwork arenas are
 * freed, and GX ownership has moved to the shutdown thread. Restores standard
 * video timings with freshly freed MEM1; if XFB allocation still fails under
 * extreme memory pressure, reprograms VI registers directly before blackout. */
void UI540_FinishShutdown(void)
{
	UI540_WaitDisarmed();
	atomic_store(&state, RETURNED);
	if(!UI540_Active()) {
		active = false;
		atomic_store(&shutdown_disarmed, false);
		return;
	}
	GXRModeObj *fallback = getVideoModeFromSwissSetting(0);
	setVideoMode(fallback);
	if(getVideoMode() != fallback) {
		updateVideoMode(fallback);
	}
	active = false;
	atomic_store(&shutdown_disarmed, false);
	print_debug("Experimental 540p: returned to normal menu mode\n");
}
#endif
