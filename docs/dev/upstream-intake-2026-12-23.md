# Swiss 12c94ed3 intake

Indigo follows the six upstream Swiss commits after `bb71b939` (`a77c5662`
through `12c94ed3`) while staying on the pinned `libogc2 r2515.b9d6dbd` SDK
(`sha256:1709b74b338981696afa9d1b831d5698a1b84ecfd6b5e2d331beb0b4415c0262`).
[Upstream comparison](https://github.com/emukidid/swiss-gc/compare/bb71b9393bbeafccb73f2c881d12d11d0efdd07b...12c94ed3829ed40d71d77a66a90a78a6fcbe12f7)

| Swiss commit | How Indigo uses it |
| --- | --- |
| `a77c5662` | Invert `SD/IDE-EXI Speed` (`SD/IDE Speed`) and `WIZnet W5500 Speed` parsing in `config.c` (`config_parse_global` and `config_parse_legacy`) so any value other than `16MHz` defaults to `EXI_SPEED32MHZ` (`32MHz`). |
| `ca5c78aa` | Adopt the `QUIRK_EXI_SPEED` degraded-speed fix in `deviceHandler-FAT.c` (`sdgecko_getSpeed(slot) != swissSettings.exiSpeed`) and `swiss.c`. Harmonize `swissSettings.w5500Speed` onto `EXI_SPEED16MHZ`/`EXI_SPEED32MHZ` (initialized from `W5500_SPEED_MHZ` in `config_init_environ()` and exported in `config_update_environ()`), displaying `27 MHz (Auto)` and `13.5 MHz` for both `SD/IDE-EXI Speed` and `WIZnet W5500 Speed` while reading legacy `Auto` values as `EXI_SPEED32MHZ` and writing standard `32MHz`/`16MHz` INI values. |
| `795f5b49` | Sync the 7 Redump title-casing updates in `cube/swiss/source/nkit.c` while keeping Indigo's Latin-1 `\x` escapes. |
| `ef3c778d`, `b9475bb6`, `12c94ed3` | Replace `swissSettings.sramStereo` with the 5-mode `enum sramSound` (`Mono`, `Stereo`, `Dolby Surround`, `Dolby Pro Logic II`, `DTS Digital Surround`), keep SRAM writing the 1-bit `SYS_SOUND_MONO`/`SYS_SOUND_STEREO` flag in `sram.c`, export/import `AUDIO_SOUND_MODE` in `config.c`, display the full sound mode in Settings and System Information (`info.c`), add `wait_press_AB()` in `IPLFontWrite.h`, allow `B` cancellation on the RetroTINK-4K and global Audio Streaming / Emulate Ethernet warnings, clamp `DTS_SOUND` if `AVE Compatibility` leaves digital/component modes, and show a 3-line Indigo confirmation warning when saving a newly selected `DTS Digital Surround` setting. |

## SDK hold (`libogc2` past `r2515.b9d6dbd`)

Upstream `libogc2` commits after `b9d6dbd1` (through `2b888231`) remain held
separately: `6ed02b7f` returns `-ENOTCONN` instead of `0` on clean TCP EOF
(`ERR_CLSD`), conflicting with `cube/swiss/source/devices/ftp/ftp_devoptab.c`
(`exitonempty`), and `17ad8523` shrinks `TCP_SND_BUF` from `36*MSS` to
`8*MSS`. None of the Swiss commits through `12c94ed3` require a newer SDK.
