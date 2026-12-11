# Swiss 2ff1dcc9 and libogc2 r2515 intake

Indigo follows the five upstream Swiss commits from `915d4fa1` through
`2ff1dcc9` alongside updating the pinned `libogc2` SDK image from
`r2500.cb7745a` to `r2515.b9d6dbd`
(`sha256:1709b74b338981696afa9d1b831d5698a1b84ecfd6b5e2d331beb0b4415c0262`).
[Upstream comparison](https://github.com/emukidid/swiss-gc/compare/915d4fa1efc76468084730284cde5e057ae0b2c2...2ff1dcc9400a9d6c8e0f6c3d4bf75db2069e029f)

| Swiss commit | How Indigo uses it |
| --- | --- |
| `a6d22a02` | Adopt C23 `<stdbit.h>` (`stdc_leading_ones`), `bswap16`/`bswap32`, `[[gnu::constructor]]`/`[[gnu::destructor]]`, `unreachable()` and `devkitppc-newlib-git` verification in `Makefile`. Retain Indigo's hardened `wiiload_read` setup and TinySMB / `libuchardet` build dependencies. |
| `651f83e4` | Adopt `SYS_GetBoardConfig()` in `main.c` and display the ArtX Orca DIP-switch bitmask in `infoGetConsoleModel()` (`gui/info.c`), formatted with a C11-compatible helper so host unit tests compile cleanly. |
| `62d7a996` | Adopt Dolphin Emulator ECID detection in `main.c`, skip `gameID_init` under `SYS_CONSOLE_EMULATOR` in `gameid.c`, simplify production-mode console identification in `patcher.c`, and report `DOLPHIN EMULATOR` in `gui/info.c` (covered by `test_upstream_console.py`). |
| `43dd4123` | Adopt the in-game BBA patch frame-size checks (`60..1514` bytes) and receive-buffer recovery across `cube/patches/bba/` (`bba.h`, `tcpip.c`, `w5500.c`, `w6100.c`, `w6300.c`). |
| `2ff1dcc9` | Adopt the `eth_mac_receive` ring-full early return in `cube/patches/base/emulator_eth.c` so a full ring does not advance `BBA_RWP` onto `BBA_RRP`. |

## SDK pairing (`libogc2 r2515.b9d6dbd`)

- `libogc2 r2515` adds `SYS_GetBoardConfig()`, `SYS_CONSOLE_EMULATOR`, NetBSD
  `reallocarr()`, a `__SYS_ReadROM` / `__SYS_{Get,Set}RTC` EXI-lock deadlock
  fix (`da2f9460`), matching WIZnet W5500/W6x00/BBA received frame-size
  validation and RX recovery in lwIP (`33a7af6d`), and `W5500_SPEED_MHZ`
  loader configuration support (`b9d6dbd1`).
- Native `reallocarr()` in `<malloc.h>` retires Indigo's
  `cube/swiss/include/indigo_reallocarr.h` compatibility shim and restores
  `cube/swiss/source/devices/deviceHandler.h` to upstream `2ff1dcc9`, removing
  two entries from `UPSTREAM` while keeping Indigo's directory OOM guards.
- `cube/swiss/Makefile` adopts `-Wno-deprecated-declarations` (upstream
  `c6af5ad1`) for the legacy `__io_gcsd*` symbols deprecated in `libogc2`.
- `cube/swiss/aesnd/UPSTREAM`, `buildtools/video_lab/sdk/provenance.json`,
  `buildtools/video_lab/sdk/video_540_driver.c`, and `docs/licenses/README.md`
  move to `b9d6dbd1e3ada75c9ef25257e3bbee6d2e1cb349`; upstream `libaesnd`,
  `libogc/video.c`, and `lwip/COPYING` are byte-identical between `r2500` and
  `r2515`.
- Moving to `libogc2 r2515`, `devkitppc-newlib-git`, and the updated BBA
  patches grew `cube/swiss/swiss.dol` by 5,824 bytes over `v3.1.0` (from
  4,521,952 to 4,527,776 bytes, crossing the prior 4,521,984-byte tripwire by
  5,792 bytes). `verify_dol.py` raises `MAX_DOL_BYTES` by 32 KiB to
  `4 * 1024 * 1024 + 352 * 1024` (4,554,752 bytes).
