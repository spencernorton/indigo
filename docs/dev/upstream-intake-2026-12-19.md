# Swiss bb71b939 intake

Indigo follows the two upstream Swiss commits after `2ff1dcc9` (`3090695b`
and `bb71b939`) while staying on the pinned `libogc2 r2515.b9d6dbd` SDK
(`sha256:1709b74b338981696afa9d1b831d5698a1b84ecfd6b5e2d331beb0b4415c0262`),
which already reads `W5500_SPEED_MHZ` inside `W5500_Init()`.
[Upstream comparison](https://github.com/emukidid/swiss-gc/compare/2ff1dcc9400a9d6c8e0f6c3d4bf75db2069e029f...bb71b9393bbeafccb73f2c881d12d11d0efdd07b)

| Swiss commit | How Indigo uses it |
| --- | --- |
| `3090695b` | Decline stock Swiss's `PAGE_HARDWARE` Settings page split: Indigo keeps its six tabbed Setup sections (`Display`, `Console`, `Storage`, `Network`, `Library`, `Developer`) and its existing `PAGE_*` value layer. |
| `bb71b939` | Adopt the `swissSettings.exiSpeed` migration from boolean `0`/`1` to `EXI_SPEED16MHZ`/`EXI_SPEED32MHZ` across `ata.c`, `deviceHandler-FAT.c`, `main.c`, `swiss.c`, `config.c`, `settings.c`, and `FrameBufferMagic.c`, and write `SD/IDE-EXI Speed` in `global.ini` while continuing to parse and retire legacy `SD/IDE Speed` on save. Retain Indigo's existing **WIZnet W5500 Speed** setting (`Auto`, `13.5 MHz`, `27 MHz`) under Setup › Network, which preserves loader-configured `W5500_SPEED_MHZ` in `Auto` mode and applies explicit `16MHz`/`32MHz` overrides on startup. |

## SDK hold (`libogc2` past `r2515.b9d6dbd`)

Upstream `libogc2` commits after `b9d6dbd1` (through `17ad8523`) are held
separately: `6ed02b7f` changes `netconn_recv()`/`net_recvfrom()` to return
`-ENOTCONN` rather than `0` on clean TCP EOF (`ERR_CLSD`), which conflicts
with `cube/swiss/source/devices/ftp/ftp_devoptab.c` expecting `0` on
`exitonempty`, and `17ad8523` reduces `TCP_SND_BUF` from `36*MSS` to `8*MSS`.
Staying on `libogc2 r2515` keeps the network stack stable while preserving
full `W5500_SPEED_MHZ` support.
