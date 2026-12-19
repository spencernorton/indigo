#ifndef UI_GAMEFLOW_LIBRARY_H
#define UI_GAMEFLOW_LIBRARY_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "ui_gameflow.h"

/* Player counts refer to local players. Zero means all, five unknown. */
bool UIGameflowLibrary_Players(const char *badges, unsigned players);
unsigned char UIGameflowLibrary_Initial(const char *title);
size_t UIGameflowLibrary_Jump(const unsigned char *initials, size_t count,
	size_t selected, bool forward);

/* The carousels' window: the selected card and four either side. Three show;
 * the fourth is there for a held stick, whose strip runs up to two cards
 * behind the selection. */
#define UI_GAMEFLOW_LIBRARY_WINDOW 9u
/* The Grid layout: five posters a row and three rows on screen. Its window
 * holds the focused row and two rows either side of it, so the row that
 * scrolls in already has its cards and posters. */
#define UI_GAMEFLOW_LIBRARY_GRID_COLUMNS 5u
#define UI_GAMEFLOW_LIBRARY_GRID_ROWS 3u
#define UI_GAMEFLOW_LIBRARY_GRID_WINDOW 25u

typedef enum {
	UI_GAMEFLOW_LIBRARY_NONE = 0,
	UI_GAMEFLOW_LIBRARY_IMAGE_FILES,
	UI_GAMEFLOW_LIBRARY_GAME_FOLDERS,
	/* Library Folders: folders of games beside the games themselves. */
	UI_GAMEFLOW_LIBRARY_FOLDERS
} uiGameflowLibraryMode_t;

typedef enum {
	UI_GAMEFLOW_LIBRARY_ENTRY_OTHER = 0,
	UI_GAMEFLOW_LIBRARY_ENTRY_SPECIAL,
	UI_GAMEFLOW_LIBRARY_ENTRY_FILE,
	UI_GAMEFLOW_LIBRARY_ENTRY_DIRECTORY
} uiGameflowLibraryEntryType_t;

typedef enum {
	UI_GAMEFLOW_LIBRARY_LOCATION_NONE = 0,
	UI_GAMEFLOW_LIBRARY_LOCATION_ROOT,
	UI_GAMEFLOW_LIBRARY_LOCATION_STRICT_LEAF,
	/* With Library Folders on: /games itself, a folder in it, and a
	 * folder in that, the deepest. */
	UI_GAMEFLOW_LIBRARY_LOCATION_FOLDERS_ROOT,
	UI_GAMEFLOW_LIBRARY_LOCATION_FOLDER,
	UI_GAMEFLOW_LIBRARY_LOCATION_SUBFOLDER
} uiGameflowLibraryLocation_t;

/* Library Folders goes two folders deep. Swiss flattens a directory that
 * matches FlattenDir, so this pattern lists everything below a second-level
 * folder in that folder: nothing deeper is ever out of reach. */
#define UI_GAMEFLOW_LIBRARY_FOLDERS_FLATTEN "*/games/*/*"

typedef struct {
	uiGameflowLibraryLocation_t location;
	uint32_t entryCount;
	uint32_t imageCount;
	uint32_t folderCount;
	/* Library Folders: folders that aren't games. */
	uint32_t subfolderCount;
	bool valid;
} uiGameflowLibraryClassifier_t;

/* relativeSlot is the card's place on the ring, or its row in a grid window
 * (0 is the focused row), where column is its column. */
typedef struct {
	uint32_t index;
	int8_t relativeSlot;
	uint8_t column;
} uiGameflowLibraryWindowSlot_t;

/* One press in the Library. Previous and next step one card; up and down
 * step one grid row; the page moves jump a page. */
typedef enum {
	UI_GAMEFLOW_LIBRARY_MOVE_PREVIOUS = 0,
	UI_GAMEFLOW_LIBRARY_MOVE_NEXT,
	UI_GAMEFLOW_LIBRARY_MOVE_UP,
	UI_GAMEFLOW_LIBRARY_MOVE_DOWN,
	UI_GAMEFLOW_LIBRARY_MOVE_PAGE_BACK,
	UI_GAMEFLOW_LIBRARY_MOVE_PAGE_ON
} uiGameflowLibraryMove_t;

typedef struct {
	uint32_t index;
	uiGameflowDirection_t direction;
	bool snap;
} uiGameflowLibraryStep_t;

typedef enum {
	UI_GAMEFLOW_LIBRARY_ART_POSTER = 0,
	UI_GAMEFLOW_LIBRARY_ART_BANNER,
	UI_GAMEFLOW_LIBRARY_ART_EMBLEM
} uiGameflowLibraryArtwork_t;

/* Normalized authored fallback-card layout. The renderer maps these values
 * through the current perspective quad, keeping BNR and procedural cards on
 * the same full-card composition at every carousel pose. */
typedef struct {
	float contentInset;
	float bannerLeft;
	float bannerTop;
	float bannerRight;
	float bannerBottom;
	float motifCenterX;
	float motifCenterY;
	float motifRadius;
	float identityTop;
	float idBaseline;
	float regionBaseline;
	float identityAlpha;
} uiGameflowLibraryFallbackLayout_t;

bool UIGameflowLibrary_IsGameImageName(const char *name);

/*
 * Parse an exact "Title [ABC123]" leaf name. IDs are deliberately limited to
 * six uppercase ASCII letters/digits so an arbitrary directory cannot enter
 * the game-only surface. Output buffers may be NULL when only validating.
 */
bool UIGameflowLibrary_ParseGameFolderName(const char *name, char gameId[7],
	char *title, size_t titleSize);

/* Optional parent is permitted only at index zero; every other entry must
 * match the homogeneous mode selected by the caller. */
bool UIGameflowLibrary_EntryEligible(uiGameflowLibraryMode_t mode,
	uint32_t index, uiGameflowLibraryEntryType_t type, const char *name);

/* Pure path + post-scan classification seam used by production dispatch and
 * the legacy-profile regression. The classifier consumes the exact sorted
 * entries that Swiss will render, including an optional parent at index 0. */
uiGameflowLibraryLocation_t UIGameflowLibrary_Locate(
	const char *gamesRoot, const char *currentPath);

/* Locate with Library Folders on: /games, a folder in it or a folder in
 * that. A "Title [ABC123]" folder is a game, never a folder of games, so
 * inside one is STRICT_LEAF as Locate has it; anywhere else is NONE. */
uiGameflowLibraryLocation_t UIGameflowLibrary_LocateFolders(
	const char *gamesRoot, const char *currentPath);

/* True for the two locations below /games, where B goes up a folder. */
bool UIGameflowLibrary_IsInsideFolder(uiGameflowLibraryLocation_t location);

/* Library Folders: whether file is folder's picture, its poster: the
 * folder's own path with ".png" on the end, case aside, so the picture sits
 * beside the folder as an app's sits beside its program (sd:/games/Nintendo
 * and sd:/games/Nintendo.png). Both are paths as the listing gives them. */
bool UIGameflowLibrary_IsFolderPicture(const char *folder, const char *file);

/* The Library's heading inside a Library Folders folder: currentPath below
 * gamesRoot in capitals, its folders joined by " / ", as "RPGS / JRPG". When
 * that is longer than size holds, the start gives way to an ellipsis so the
 * folder shown still ends it ("\205 / JRPG"), and a name too long even alone
 * is cut at its end. Returns false, with heading empty, anywhere but below
 * gamesRoot. */
bool UIGameflowLibrary_FolderHeading(const char *gamesRoot,
	const char *currentPath, char *heading, size_t size);

/* Home's B LIBRARY route may promote an exact root /games directory from an
 * already-scanned device root. Files, lookalike names, and deeper paths are
 * rejected before production copies a directory handle. */
bool UIGameflowLibrary_IsGamesRootEntry(const char *gamesRoot,
	uiGameflowLibraryEntryType_t type, const char *entryPath);

/* Explicit Autoload and Recent=On requests retain Swiss's existing direct
 * startup behavior. Normal, Lazy, and empty-Recent boots reveal Home. */
bool UIGameflowLibrary_ShouldStartHome(bool hasAutoload, bool hasRecent,
	bool recentAutoEnabled);

/* The Library shows a location's games and skips everything else there: a
 * text file, a picture, a folder that isn't a game. Games are disc images,
 * or at the root "Title [ABC123]" folders. With Library Folders off, one
 * Library can't show both, so a root with loose images beside game folders
 * stays Swiss's list, as does a location with no games. ClassifierAdd returns
 * false only when the list can't be a Library at all (outside /games, or
 * ".." not first).
 * Library Folders' locations take images, game folders and folders of games
 * together (FOLDERS), or images alone as IMAGE_FILES, the same Library a
 * flattened /games shows; the deepest folder takes images only, since Swiss
 * lists what its folders hold. With Library Folders on, /games and its folders
 * with no games stay a Library (IMAGE_FILES), with only their way back. */
void UIGameflowLibrary_ClassifierInit(uiGameflowLibraryClassifier_t *state,
	uiGameflowLibraryLocation_t location);
bool UIGameflowLibrary_ClassifierAdd(uiGameflowLibraryClassifier_t *state,
	uiGameflowLibraryEntryType_t type, const char *name);
uiGameflowLibraryMode_t UIGameflowLibrary_ClassifierFinish(
	const uiGameflowLibraryClassifier_t *state);

/* How one entry of a Library behaves: an image as IMAGE_FILES, a game
 * folder as GAME_FOLDERS, and, in FOLDERS, any other folder as NONE (A
 * opens it). Outside FOLDERS every entry takes the Library's mode. */
uiGameflowLibraryMode_t UIGameflowLibrary_EntryMode(
	uiGameflowLibraryMode_t mode, uiGameflowLibraryEntryType_t type,
	const char *name);

/* Both supported library layouts own Game Detail: strict roots expose folder
 * cards, while Swiss's default games-directory flattening exposes their child
 * images directly. */
bool UIGameflowLibrary_UsesRetainedDetail(uiGameflowLibraryMode_t mode,
	uiGameflowLibraryEntryType_t type);

/* A ready retail cover always wins. Missing, corrupt, or still-loading cover
 * data falls back to a valid BNR and then to the code-native emblem. */
uiGameflowLibraryArtwork_t UIGameflowLibrary_ChooseArtwork(
	bool posterReady, bool bannerReady);

/* Build the near-card fallback composition. Returns false for non-finite-like
 * or far slots that the renderer deliberately does not decorate. */
bool UIGameflowLibrary_BuildFallbackLayout(float visualSlot,
	uiGameflowLibraryFallbackLayout_t *layout);

/* Derive a short, presentation-only video-region label from a validated
 * six-character GameCube ID. Unknown or incomplete IDs stay truthful. */
const char *UIGameflowLibrary_RegionLabel(const char *gameId);

/* Selected, -1, +1, -2, +2, -3, +3, -4, +4 with duplicate indices removed.
 * On a two-item ring, the sole neighbor is oriented to the side implied by
 * directionHint so relativeSlot + carouselTravel keeps the old card centered. */
size_t UIGameflowLibrary_BuildWindow(uint32_t itemCount,
	uint32_t selectedIndex, uiGameflowDirection_t directionHint,
	uiGameflowLibraryWindowSlot_t slots[UI_GAMEFLOW_LIBRARY_WINDOW]);

/*
 * Where one press moves the selection. columns is 0 for a ring of cards and
 * the row length for a grid; page is in cards on a ring, rows in a grid.
 *   Previous/next: one card, from the last card to the first and back.
 *   Up/down (grid only): the card above or below in the same column, from
 *     the last row to the first and back. The last row can be short: a
 *     column it lacks lands on its last card.
 *   Page back/on: a page, stopping at the first or last card (row), and
 *     from there to the other end. Pages snap instead of sliding.
 * Returns false, leaving *step alone, for an empty library or a move the
 * layout lacks.
 */
bool UIGameflowLibrary_Move(uint32_t itemCount, uint32_t columns,
	uint32_t selectedIndex, uiGameflowLibraryMove_t move, uint32_t page,
	uiGameflowLibraryStep_t *step);

/*
 * A grid's cards around the selection: the focused row (0) and two rows
 * above and below it, each row's cards nearest the selected column first,
 * with no card twice. The rows wrap, so above the first row is the last
 * one. With only two rows, the other row goes above after a move down
 * (rowDirection NEXT) and below after a move up, so the row that was
 * focused stays where it was; with none yet, it keeps the rows' order.
 */
size_t UIGameflowLibrary_BuildGridWindow(uint32_t itemCount,
	uint32_t selectedIndex, uint32_t columns,
	uiGameflowDirection_t rowDirection,
	uiGameflowLibraryWindowSlot_t slots[UI_GAMEFLOW_LIBRARY_GRID_WINDOW]);

#endif
