#!/usr/bin/env python3
"""Check the packaged menu and recovery chord in native Dolphin frame dumps."""

import argparse
from pathlib import Path
import tempfile
import zipfile

import numpy as np

import card
import run


def inspect_frame(route, name, recovery=False):
    frames = route.emulator.folder_frames
    span = frames.begin(name)
    frames.end(span)
    rgb = span["samples"][-1][1]
    route.shot(name, rgb)
    size = (640, 480) if recovery else (720, 540)
    route.check(name + " native framebuffer", rgb.shape == (size[1], size[0], 3),
                width=rgb.shape[1], height=rgb.shape[0])
    if recovery:
        route.check("normal menu visible after recovery", rgb.std() > 12)
        return rgb
    # The right copy begins at x=368, the lower one at y=270. Inspect
    # each half of each join separately, including chroma and the center.
    pixels = rgb.astype(np.int16)
    contrast = []
    edges = []
    for rows in (pixels[:270], pixels[270:]):
        edges.append(np.abs(rows[:, 368] - rows[:, 367]).mean(axis=0))
        contrast.extend([rows[:, :368].std(), rows[:, 368:].std()])
    for cols in (pixels[:, :368], pixels[:, 368:]):
        edges.append(np.abs(cols[270] - cols[269]).mean(axis=0))
    route.check(name + " four populated tiles and continuous joins",
                min(contrast) > 8 and np.max(edges) < 30,
                weakest_tile=round(float(min(contrast)), 2),
                largest_channel_step=round(float(np.max(edges)), 2))
    return pixels


def check_menu(package, out):
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        sd, disc, dol = work / "card.img", work / "boot.iso", work / "ipl.dol"
        card.build_card(sd, package, boot_iso=True,
                        settings="Swiss Video Mode=540p60\nLibrary Layout=Grid\nMenu Widescreen=Yes\n")
        disc.write_bytes(card.read_card(sd, "boot.iso"))
        with zipfile.ZipFile(package) as archive:
            dol.write_bytes(archive.read("ipl.dol"))
        emu = run.Emulator(dol, disc, work, out, "ntsc", "gcloader", sd, "component",
                           exact_textures=True, exact_copies=True, native_video=True)
        route = run.Route(emu, out, region="ntsc", storage="gcloader", menu_wide=True, cable="component")
        try:
            route.pause(10)
            route.plug_in()
            route.pause(0.4)
            home = inspect_frame(route, "home")
            route.check("saved digital mode reached", "NTSC 540p60 (720x540" in emu.log.read_text(errors="replace"))

            def move(key, name):
                route.press(key, 0.2)
                route.pause(2.2)
                return inspect_frame(route, name)

            turned = move("RIGHT", "turn")
            route.check("Home face label changed", np.abs(home[402:448] - turned[402:448]).sum() > 15000)
            move("LEFT", "library-face")
            grid = move("A", "grid")
            route.check("Library heading and poster colors",
                        int((grid[25:65, 250:470].max(axis=2) > 108).sum()) > 80 and
                        int((np.ptp(grid[60:420, 145:575], axis=2) > 65).sum()) > 1000)
            scroll = move("DOWN", "scroll")
            route.check("Grid selection moves", np.abs(grid[60:417] - scroll[60:417]).mean() > 2)
            move("B", "back")
            try:
                route.pad.hold("L", "R", "B")
                route.pause(0.5)
            finally:
                route.pad.hold()
            route.pause(2.2)
            inspect_frame(route, "recover", recovery=True)
            route.check("recovery acknowledged", "returned to normal menu mode" in emu.log.read_text(errors="replace"))
        finally:
            emu.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    check_menu(args.package, args.out)
