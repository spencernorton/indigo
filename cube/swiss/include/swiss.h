/* swiss.h 
	- defines and externs
 */

#ifndef SWISS_H
#define SWISS_H
#include <gccore.h>
#include <string.h>
#include <unistd.h>
#include <stdint.h>
#include <stdio.h>
#include <ogcsys.h>
#include <ogc/exi.h>
#include "gcm.h"
#include "util.h"
#include "files.h"
#include "video.h"
#include "input.h"
#include <sdcard/card_cmn.h>
#include "config.h"
#include "deviceHandler.h"
#include "gui/FrameBufferMagic.h"

#define in_range(x, a, b) (((x) >= (a)) && ((x) <= (b)))

#define RECENT_MAX 8
#define FILES_PER_PAGE 8
#define FILES_PER_PAGE_CAROUSEL 9
extern int current_view_start;
extern int current_view_end;
extern int curMenuSelection;	      //menu selection
extern int curSelection;		      //entry selection
extern int needsDeviceChange;
extern int needsRefresh;
extern int curMenuLocation;

extern char* _menu_array[];
extern file_handle curFile;
extern file_handle curDir;
extern char IPLInfo[256] __attribute__((aligned(32)));
extern dvdcmdblk DVDCommandBlock;
extern dvdcmdblk DVDInquiryBlock;
extern dvdcmdblk DVDStopMotorBlock;
extern dvddrvinfo DVDDriveInfo[2];
static u16* const DVDDeviceCode = (u16*)0x800030E6;
extern dvddiskid* DVDDiskID;
extern DiskHeader GCMDisk;
static u8* const PADSpec = (u8*)0x800030E9;

extern u32 __PADFixBits;
extern u32 __PADDisableRecalibration(s32 disable);
extern u32 __PADDisableRumble(s32 disable);

extern u32 sdgecko_getAddressingType(s32 drv_no);
extern u32 sdgecko_getTransferMode(s32 drv_no);
extern u32 sdgecko_getDevice(s32 drv_no);
extern void sdgecko_setDevice(s32 drv_no, u32 dev);
extern u32 sdgecko_getSpeed(s32 drv_no);
extern void sdgecko_setSpeed(s32 drv_no, u32 freq);
extern u32 sdgecko_getPageSize(s32 drv_no);
extern s32 sdgecko_setPageSize(s32 drv_no, u32 size);
extern s32 sdgecko_enableCRC(s32 drv_no, bool enable);
extern s32 sdgecko_readCID(s32 drv_no);
extern s32 sdgecko_readCSD(s32 drv_no);
extern s32 sdgecko_readStatus(s32 drv_no);

extern syssram* __SYS_LockSram(void);
extern syssramex* __SYS_LockSramEx(void);
extern u32 __SYS_UnlockSram(u32 write);
extern u32 __SYS_UnlockSramEx(u32 write);
extern u32 __SYS_SyncSram(void);
extern u32 __SYS_GetRTC(u32 *gctime);
extern void __SYS_InitTime(void);
extern u32 __SYS_CheckSram(void);
extern void __SYS_ReadROM(void *buf,u32 len,u32 offset);
extern u8 __SYS_SetTAUCalibration(s8 calib);

extern void menu_loop();
extern void boot_dol(file_handle* file, int argc, char *argv[]);
/* wiiload.c: whether the sections a DOL or ELF header names, and its entry
 * point's argument words, lie inside its size bytes; raw (a BIN) checks only
 * the size. */
extern bool wiiload_image_valid(const u8 *image, size_t size, bool raw);
extern bool manage_file();
/* manage_file with its box's choice made (MANAGE_ASK: ask) and, for Copy
 * and Move, the destination folder (NULL: ask). */
#define MANAGE_ASK (-1)
extern bool manage_file_ex(int option, const char *destDir);
extern void load_file();
extern int check_game(file_handle *file, file_handle *file2, ExecutableFile *filesToPatch);
extern int cheats_game();
extern void install_game();
extern int info_game(ConfigEntry *config);
extern void settings();
extern void credits();

extern void select_speed();
extern int select_slot();
extern void select_device(int type);
extern bool select_dest_dir(file_handle* initial, char* selection);
extern bool choose_library_path(char *selection, size_t size);

typedef struct {
	int cubebootInvoked;
	int disableRecalibration;
	int disableRumble;
	int enableUSBGecko; // Debug prints over USBGecko
	int waitForUSBGecko;
	int simulatedMemSize;
	int hasDVDDrive;	// 0 if none, 1 if something
	int hasFlippyDrive;
	int exiSpeed;
	int uiVMode;	// What mode to force Swiss into
	int appsVMode;
	int gameVMode;	// What mode to force a Game into
	int gameVModeNtsc;
	int gameVModePal;
	int forceHScale;
	short forceVOffset;
	int forceVFilter;
	int forceVJitter;
	int fixPixelCenter;
	int disableDithering;
	int forceAnisotropy;
	int forceWidescreen;
	int fontEncode;
	int audioStreaming;
	int forcePollRate;
	int invertCStick;
	int swapCStick;
	int triggerLevel;
	int wiirdDebug;	// Enable WiiRD debug
	int wiirdEngine;
	int hideUnknownFileTypes;
	int disableUIAnimations;	// 0 = menu animations on (default)
	int reduceUIAnimations;	// 1 = faster required motion, no decorative travel
	int disablePanelTransparency;	// 0 = translucent menu panels on (default)
	int disableAnimatedBackdrop;	// 0 = animated backdrop drift on (default)
	int disableMenuMusic;	// 0 = ambient menu music on (default)
	int disableMenuSFX;	// 0 = menu nav/select sounds on (default)
	int uiColor;	// UI_COLOR_INDIGO (default): the menus' color
	int uiBackdropColor;	// 0 (default): the backdrop follows uiColor; else 1 + a UI_COLOR_ value
	int uiWaveColor;	// the waves behind the cube, the same way
	int menuWidescreen;	// 0 = 4:3 (default); 1 = the menus drawn for a 16:9 TV (gui/ui_stage.h)
	int menuLanguage;	// UI_LANG_ENGLISH (default) or another UI_LANG_ value: the menus' words (gui/ui_lang.h)
	int libraryIcon;	// each Home face's icon: a choice 0-3 of its own four (gui/ui_home.h)
	int sourceIcon;
	int settingsIcon;
	int systemIcon;
	int upFace;	// the Home face on each of Library's sides: a choice of upFaceStr and the others
	int leftFace;	// (gui/settings.c, UIHome_SideFace); 0 = the side's default: Source up, Settings left, System right, Apps down
	int rightFace;
	int downFace;
	int cubeStyle;	// uiHomeCubeStyle_t (gui/ui_home.h): 0 = Infinite, a ring of faces (default); 1 = Classic, a face on each side
	int clockPosition;	// CLOCK_RIGHT (default), CLOCK_LEFT or CLOCK_OFF: the time
	int temperaturePosition;	// the same three for the temperature dial
	int waveSpeed;	// WAVE_SPEED_NORMAL (default), WAVE_SPEED_FAST or WAVE_SPEED_SLOW: how fast the waves drift
	int libraryLayout;	// saved indices 0..4: 3D Boxes (default), Vertical, Grid, Spotlight or Jewel Case; gameflowLayout() resolves the renderer
	int stillDiscs;	// 1 = the Jewel Case's disc rests; 0 = it spins (default). Z in the Jewel Case
	int libraryFolders;	// 1 = the Library shows folders in /games, two deep; 0 = one list of games (default)
	char libraryFoldersFlattenDir[PATHNAME_MAX];	// FlattenDir as saved, while Library Folders sets its own
	int hideDetailSaves;	// 1 = a game's details never read the memory cards; 0 = they show two or more save copies (default)
	int alwaysShowDetailSaves;	// with hideDetailSaves off, show the Saves box even with one copy or none; 0 = two or more (default)
	int idleAnimation;	// how the cube moves while Home rests: 0 = Calm, a slight drift (default); 1 = Sway, left and right
	int hideWaves;	// 1 = no waves behind the cube; 0 = the waves (default)
	int hideHomeControls;	// 1 = Home shows no button hints under the cube; 0 = it shows them (default)
	int hideFaceLabels;	// 1 = Home shows no face name under the cube; 0 = it shows it (default)
	int sram60Hz;
	int sramProgressive;
	int sramSound;
	int initDVDDriveAtStart;
	int stopMotor;
	int configAudioBuffer;
	int enableFileManagement;
	int disableMCPGameID;
	int disableVideoPatches;
	int forceVideoActive;
	int forceDTVStatus;
	int lastDTVStatus;
	int pauseAVOutput;
	int emulateAudioStream;
	int emulateReadSpeed;
	int emulateEthernet;
	int emulateMemoryCard;
	int disableMemoryCard;
	int disableHypervisor;
	int preferCleanBoot;
	s8 sramHOffset;
	u8 sramBoot;
	s8 sramTemperature;
	u8 sramLanguage;
	u8 sramVideo;
	char rt4kHostIp[16];
	u16 rt4kPort;
	bool rt4kOptim;
	char smbUser[32];		//20
	char smbPassword[32];	//16
	char smbShare[128];		//80
	char smbServerIp[16];	//80
	char ftpUserName[64];
	char ftpPassword[32];
	char ftpHostIp[16];
	u16 ftpPort;
	bool ftpUsePasv;
	char fspHostIp[16];
	u16 fspPort;
	char fspPassword[32];
	u16 fspPathMtu;
	char bbaLocalIp[16];
	u16 bbaNetmask;
	char bbaGateway[16];
	bool bbaUseDhcp;
	bool ntpSync;	// Sync Clock: set the clock from ntpHostIp when the network starts (gui/time_sync.c)
	char ntpHostIp[16];
	char timeZone[64];	// a location or POSIX TZ string; empty keeps the console's offset from UTC
	int updateChannel;	// 0 = Stable (default), 1 = Release candidate: which releases the updater offers (gui/ui_update.h)
	char updateServer[64];	// [http://]IPv4[:port][/folder] serving the update files; empty uses UPDATE_DEFAULT_SERVER (gui/update.h)
	bool skipStartupUpdates;	// StartupUpdates=No suppresses the online check
	bool labServer;	// LabServer: the console lab's port, off by default (gui/ui_lab.h)
	char logHost[24];	// LogHost: address[:port] that gets each print_debug line over UDP; empty = none
	int autoBoot;
	int autoCheats;
	int igrType;
	int initNetworkAtStart;
	int w5500Speed; /* EXI_SPEED16MHZ / EXI_SPEED32MHZ */
	int aveCompat;
	int rt4kProfile;
	u8 configDeviceId;	// see deviceHandler.h
	int fileBrowserType;
	int appsBrowserType;
	int gameBrowserType;
	int bs2Boot;
	int showHiddenFiles;
	int recentListLevel;	// off, lazy, on
	int gcloaderHwVersion;
	char gcloaderTopVersion[32];
	char autoload[PATHNAME_MAX];
	char flattenDir[PATHNAME_MAX];
	char saveFolder[PATHNAME_MAX];	// Memory Cards' folder on the settings device; empty is swiss/saves
	char libraryPath[PATHNAME_MAX];	// the Library's folder, device and all; empty finds /games
	char recent[RECENT_MAX][PATHNAME_MAX];
} SwissSettings;
extern SwissSettings swissSettings;
void config_defaults_from(ConfigEntry *entry, const SwissSettings *settings);

enum enableUSBGecko
{
	USBGECKO_OFF=0,
	USBGECKO_MEMCARD_SLOT_A,
	USBGECKO_MEMCARD_SLOT_B,
	USBGECKO_SERIAL_PORT_2,
	USBGECKO_MAX
};

enum clockPosition
{
	CLOCK_RIGHT=0,
	CLOCK_LEFT,
	CLOCK_OFF,
	CLOCK_POSITION_MAX
};

/* Normal is 0, the default; RIGHT steps Normal, Fast, Slow, so from Normal
 * RIGHT goes faster and LEFT slower. */
enum waveSpeed
{
	WAVE_SPEED_NORMAL=0,
	WAVE_SPEED_FAST,
	WAVE_SPEED_SLOW,
	WAVE_SPEED_MAX
};

enum uiColor
{
	UI_COLOR_INDIGO=0,
	UI_COLOR_AZURE,
	UI_COLOR_EMERALD,
	UI_COLOR_GOLD,
	UI_COLOR_SPICE,
	UI_COLOR_CRIMSON,
	UI_COLOR_ROSE,
	UI_COLOR_JET_BLACK,
	UI_COLOR_MAX
};

enum sramSound
{
	MONO_SOUND=0,
	STEREO_SOUND,
	SURROUND_SOUND,
	DPL2_SOUND,
	DTS_SOUND,
	SRAM_SOUND_MAX
};

enum aveCompat
{
	AVE_N_DOL_COMPAT=0,
	AVE_P_DOL_COMPAT,
	CMPV_DOL_COMPAT,
	GCDIGITAL_COMPAT,
	GCVIDEO_COMPAT,
	AVE_RVL_COMPAT,
	AVE_COMPAT_MAX
};

enum fileOptions
{
	COPY_OPTION=0,
	MOVE_OPTION,
	DELETE_OPTION,
	RENAME_OPTION,
	HIDE_OPTION
};

enum fileBrowserTypes
{
	BROWSER_STANDARD=0,
	BROWSER_FULLWIDTH,
	BROWSER_CAROUSEL,
	BROWSER_MAX
};

#endif 
