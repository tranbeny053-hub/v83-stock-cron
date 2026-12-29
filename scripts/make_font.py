"""UCPE Arcade: a pixel typeface of our own with every Vietnamese mark. No outside font or licence.

Every shape is drawn in the tables below. This writes the font as base64 text, the form in which the
app keeps it: Hugging Face refuses a push that holds a binary file. The app decodes it at
/assets/ucpe-arcade.woff. Standard library only, no network.

    python -I scripts/make_font.py            writes frontend/assets/ucpe-arcade.woff.b64
    python -I scripts/make_font.py other.b64  writes another file instead

The tables of the font are the same on every machine. Their compressed bytes are the same wherever
Python uses the usual zlib.

Grid: capital height 10 rows, stems 2. Seven rows above for the marks, three below for the dot. One
em is 16 rows, so 16, 24, 32 and 48 px stand on whole device pixels. Small letters are drawn as
capitals (the text itself keeps its case).
"""

import base64
import struct
import sys
import unicodedata
import zlib
from pathlib import Path

ASSET = Path(__file__).resolve().parents[1] / "frontend" / "assets" / "ucpe-arcade.woff.b64"
UNIT = 64  # font units of one row
EM = 16 * UNIT
TOP, BOTTOM = 17, 3  # rows above and below the baseline
# The scripts the font says it is for (OS/2 table): Basic Latin, Latin-1, Latin Extended-A and -B,
# and Latin Extended Additional, where most Vietnamese capitals with two marks are.
UNICODE_RANGES = (0, 1, 2, 3, 29)

LETTERS = {
    "A": ".#####. ####### ##...## ##...## ##...## ####### ####### ##...## ##...## ##...##",
    "B": "######. ####### ##...## ##...## ######. ######. ##...## ##...## ####### ######.",
    "C": ".#####. ####### ##...## ##..... ##..... ##..... ##..... ##...## ####### .#####.",
    "D": "######. ####### ##...## ##...## ##...## ##...## ##...## ##...## ####### ######.",
    "E": "###### ###### ##.... ##.... #####. #####. ##.... ##.... ###### ######",
    "F": "###### ###### ##.... ##.... #####. #####. ##.... ##.... ##.... ##....",
    "G": ".#####. ####### ##...## ##..... ##.#### ##.#### ##...## ##...## ####### .#####.",
    "H": "##...## ##...## ##...## ##...## ####### ####### ##...## ##...## ##...## ##...##",
    "I": "#### #### .##. .##. .##. .##. .##. .##. #### ####",
    "J": "...### ...### ....## ....## ....## ....## ##..## ##..## ###### .####.",
    "K": "##...## ##..### ##.###. #####.. ####... ####... #####.. ##.###. ##..### ##...##",
    "L": "##.... ##.... ##.... ##.... ##.... ##.... ##.... ##.... ###### ######",
    "M": (
        "##.....## ###...### ####.#### ######### ##.###.## ##..#..## ##.....## ##.....## "
        "##.....## ##.....##"
    ),
    "N": (
        "##....## ###...## ####..## #####.## ######## ##.##### ##..#### ##...### ##....## "
        "##....##"
    ),
    "O": ".#####. ####### ##...## ##...## ##...## ##...## ##...## ##...## ####### .#####.",
    "P": "######. ####### ##...## ##...## ####### ######. ##..... ##..... ##..... ##.....",
    "Q": (
        ".#####.. #######. ##...##. ##...##. ##...##. ##...##. ##.#.##. ##.####. #######. "
        ".####.##"
    ),
    "R": "######. ####### ##...## ##...## ####### ######. #####.. ##.###. ##..### ##...##",
    "S": ".#####. ####### ##...## ##..... ######. .###### .....## ##...## ####### .#####.",
    "T": (
        "######## ######## ...##... ...##... ...##... ...##... ...##... ...##... ...##... "
        "...##..."
    ),
    "U": "##...## ##...## ##...## ##...## ##...## ##...## ##...## ##...## ####### .#####.",
    "V": "##...## ##...## ##...## ##...## ##...## ##...## ###.### .#####. ..###.. ...#...",
    "W": (
        "##......## ##......## ##......## ##......## ##..##..## ##..##..## ##.####.## ########## "
        "####..#### ###....###"
    ),
    "X": "##...## ##...## ###.### .#####. ..###.. ..###.. .#####. ###.### ##...## ##...##",
    "Y": (
        "##....## ##....## ###..### .######. ..####.. ...##... ...##... ...##... ...##... "
        "...##..."
    ),
    "Z": "####### ####### ....### ...###. ..###.. .###... ###.... ##..... ####### #######",
    "0": ".#####. ####### ##...## ##...## ##...## ##...## ##...## ##...## ####### .#####.",
    "1": "...##.. ..###.. .####.. .####.. ...##.. ...##.. ...##.. ...##.. .###### .######",
    "2": ".#####. ####### ##...## .....## ....### ..####. .###... ###.... ####### #######",
    "3": ".#####. ####### ##...## .....## ..####. ..####. .....## ##...## ####### .#####.",
    "4": "....### ...#### ..##### .###.## ###..## ##...## ####### ####### .....## .....##",
    "5": "####### ####### ##..... ######. ####### .....## .....## ##...## ####### .#####.",
    "6": ".#####. ####### ##..... ##..... ######. ####### ##...## ##...## ####### .#####.",
    "7": "####### ####### .....## ....### ....##. ...###. ...##.. ..###.. ..##... ..##...",
    "8": ".#####. ####### ##...## ##...## .#####. .#####. ##...## ##...## ####### .#####.",
    "9": ".#####. ####### ##...## ##...## ####### .###### .....## .....## ####### .#####.",
}

# Signs: rows from the capital's top (10 rows), or "row|rows" to start at another row.
SIGNS = {
    ".": "8|## ##",
    ",": "8|## ## ## #.",
    ":": "2|## ## .. .. .. ## ##",
    ";": "2|## ## .. .. .. ## ## ## #.",
    "!": "0|## ## ## ## ## ## ## .. ## ##",
    "?": ".#####. ####### ##...## .....## ...#### ..####. ..##... ....... ..##... ..##...",
    "'": "0|## ## ##",
    '"': "0|##.## ##.## ##.##",
    "\u2019": "0|## ## .#",
    "\u201c": "0|##.## ##.## #..#.",
    "\u201d": "0|##.## ##.## .#..#",
    "(": ".### ###. ##.. ##.. ##.. ##.. ##.. ##.. ###. .###",
    ")": "###. .### ..## ..## ..## ..## ..## ..## .### ###.",
    "[": "#### #### ##.. ##.. ##.. ##.. ##.. ##.. #### ####",
    "]": "#### #### ..## ..## ..## ..## ..## ..## #### ####",
    "/": "....## ....## ...### ...##. ..###. ..##.. .###.. .##... ##.... ##....",
    "-": "4|##### #####",
    "\u2013": "4|####### #######",
    "\u2014": "4|########## ##########",
    "_": "9|####### #######",
    "+": "2|..##.. ..##.. ###### ###### ..##.. ..##..",
    "\u00b1": "1|..##.. ..##.. ###### ###### ..##.. ..##.. ...... ###### ######",
    "\u00d7": "2|##..## ###### .####. .####. ###### ##..##",
    "=": "3|###### ###### ...... ###### ######",
    "<": "2|...## ..### .###. ###.. .###. ..### ...##",
    ">": "2|##... ###.. .###. ..### .###. ###.. ##...",
    "%": (
        "###.....## #.#....### ###...###. .....###.. ....###... ...###.... ..###..... .###...### "
        "###....#.# ##.....###"
    ),
    "&": ".####.. ######. ##..##. ##.##.. .###... ####.## ##.#### ##..##. ####### .###.##",
    "#": ".##.##. .##.##. ####### ####### .##.##. .##.##. ####### ####### .##.##. .##.##.",
    "*": "1|##.##.## .######. ..####.. .######. ##.##.##",
    "@": ".#####. ####### ##...## ##.#### ##.#### ##.#### ##.###. ##..... ####### .######",
    "\u00b7": "4|## ##",
    "\u2022": "3|.##. #### #### .##.",
    "\u2026": "8|##.##.## ##.##.##",
    "\u00b0": "0|.##. #..# #..# .##.",
    "$": ".#####. ####### ##.#.## ##.#... ######. .###### ...#.## ##.#.## ####### .#####.",
    "\u00a9": (
        ".######. #......# #.####.# #.#..#.# #.#....# #.#....# #.#..#.# #.####.# #......# "
        ".######."
    ),
    "\u20ab": "....##. ..##### ....##. .#####. ######. ##..##. ##..##. ######. .#####. .......",
    "\u20bf": (
        "..#.#... ######.. #######. ##...##. ######.. ######.. ##...##. #######. ######.. "
        "..#.#..."
    ),
    "\u2192": "1|...##... ....##.. ######## ######## ....##.. ...##... ........",
    "\u2190": "1|...##... ..##.... ######## ######## ..##.... ...##... ........",
    "\u25b6": "0|##...... ####.... ######.. ######## ######## ######.. ####.... ##......",
    "\u25bc": "2|########## .########. ..######.. ...####... ....##....",
    "\u25b2": "2|....##.... ...####... ..######.. .########. ##########",
    "\u25a0": "2|####### ####### ####### ####### ####### ####### #######",
    "\u2715": "1|##....## ###..### .######. ..####.. ..####.. .######. ###..### ##....##",
    "\u2713": (
        "1|........## .......### ......###. ##...###.. ###.###... .#####.... ..###..... "
        "...#......"
    ),
}

# Pictures for lamps, tabs and buttons, 12 rows high, starting one row above the capitals.
ICONS = {
    0xE001: (  # liquidity: a drop
        "....##.... ....##.... ...####... ...####... ..######.. .########. "
        ".########. ########## ##.####### ##..###### .########. ..######.."
    ),
    0xE002: (  # extreme movement: a bolt
        ".....####. ....####.. ...####... ..####.... .########. ########.. "
        "...####... ..####.... ..###..... .###...... .##....... ##........"
    ),
    0xE003: (  # cost: a coin with a square hole
        "....####.... ..########.. .##########. .##########. ####....#### ####....#### "
        "####....#### ####....#### .##########. .##########. ..########.. ....####...."
    ),
    0xE004: (  # evidence: an eye that sees a target
        "............ ...######... .##########. ###......### ##..####..## ##.######.## "
        "##.######.## ##..####..## ###......### .##########. ...######... ............"
    ),
    0xE005: (  # clock
        "...######... .########## .##..##..##. ##...##...## ##...##...## ##...##...## "
        "##...#####.# ##...#####.# ##........## .##......##. .##########. ...######..."
    ),
    0xE006: (  # star: followed coins
        ".....##..... .....##..... ....####.... ############ ############ .##########. "
        "..########.. ..########.. .####..####. .###....###. ###......### ##........##"
    ),
    0xE007: (  # gear: technical
        "....####.... .##.####.##. .##########. ..########.. ####....#### ####....#### "
        "####....#### ####....#### ..########.. .##########. .##.####.##. ....####...."
    ),
    0xE008: (  # the grid of the overview
        "#####..##### #####..##### #####..##### #####..##### #####..##### ............ "
        "............ #####..##### #####..##### #####..##### #####..##### #####..#####"
    ),
    0xE009: (  # warning triangle
        ".....##..... .....##..... ....####.... ....####.... ...##..##... ...##..##... "
        "..###..###.. ..###..###.. .##########. .####..####. ############ ############"
    ),
    0xE00A: (  # disk: kept
        "##########.. ##.#####.##. ##.###.#.### ##.###.#.### ##.#####.### ############ "
        "############ ##........## ##.######.## ##........## ##.######.## ############"
    ),
    0xE00B: (  # again: one arrow round a circle (two arrows were taken for a swap of coins)
        "...######.## .########## ###....##### ##....###### ##.....##### ##.......... "
        "##.......... ##........## ##........## ###......### .##########. ...######..."
    ),
    0xE00C: (  # door: sign out
        "########.... ########.... ##........#. ##........## ##...####### ##...######## "
        "##...######## ##...####### ##........## ##........#. ########.... ########...."
    ),
}

CIRCUMFLEX = "...#... .#####. ##...##".split()
BREVE = "##...## ###.### .#####.".split()
TONES = {
    "\u0301": "...### ..###. .###..".split(),
    "\u0300": "###... .###.. ..###.".split(),
    "\u0309": "####. ...## .###.".split(),
    "\u0303": ".###.## ####### ##.###.".split(),
}
HORN = ["##", "##", "#."]  # beside the capital's upper right, from one row above it


class Drawing:
    """Filled cells, x to the right, y as rows above the baseline (row 0 stands on it)."""

    def __init__(self, width):
        self.width = width
        self.cells = set()

    def put(self, rows, left, top):
        for down, row in enumerate(rows):
            for right, mark in enumerate(row):
                if mark == "#":
                    self.cells.add((left + right, top - down))


def rows_of(text):
    first, _, rest = text.partition("|")
    start, body = (int(first), rest) if rest else (0, text)
    rows = body.split()
    width = max(len(row) for row in rows)
    return start, [row.ljust(width, ".") for row in rows], width


def letter(char):
    """A capital with its marks, built from its canonical parts."""

    if char == "\u0110":  # D with a stroke
        start, rows, width = rows_of(LETTERS["D"])
        made = Drawing(width + 1)
        made.put(rows, 1, 9)
        made.put(["#####", "#####"], 0, 5)
        return made
    parts = unicodedata.normalize("NFD", char)
    base, marks = parts[0], parts[1:]
    _, rows, width = rows_of(LETTERS[base])
    made = Drawing(width)
    made.put(rows, 0, 9)
    if "\u031b" in marks:
        made.width = width + 2
        made.put(HORN, width, 10)
        made.cells.add((width - 1, 8))
    above = 11  # the lowest row of a mark: one row of air over the capital
    middle = width / 2
    if "\u0302" in marks or "\u0306" in marks:
        shape = CIRCUMFLEX if "\u0302" in marks else BREVE
        made.put(shape, round(middle - 3.5), above + 2)
        above += 3
        if any(mark in TONES for mark in marks):
            above += 1
            middle += 1 if "\u0303" not in marks else 0
    for mark in marks:
        if mark in TONES:
            shape = TONES[mark]
            wide = len(shape[0])
            made.put(shape, round(middle - wide / 2), min(above, 14) + 2)
        if mark == "\u0323":
            made.put(["##", "##"], round(width / 2 - 1), -2)
    # A mark may stand left of a narrow letter: move the whole drawing in.
    least = min(x for x, _ in made.cells)
    if least < 0:
        made.cells = {(x - least, y) for x, y in made.cells}
        made.width -= least
    made.width = max(made.width, max(x for x, _ in made.cells) + 1)
    return made


def drawings():
    made = {}
    for char in LETTERS:
        made[ord(char)] = letter(char)
    marked = []
    for base in "AĂÂEÊIOÔƠUƯY":
        for tone in ["", "\u0301", "\u0300", "\u0309", "\u0303", "\u0323"]:
            marked.append(unicodedata.normalize("NFC", base + tone))
    for char in [*marked, "Đ"]:
        if ord(char) not in made:
            made[ord(char)] = letter(char)
    for char, text in SIGNS.items():
        start, rows, width = rows_of(text)
        made[ord(char)] = Drawing(width)
        made[ord(char)].put(rows, 0, 9 - start)
    for code, text in ICONS.items():
        _, rows, width = rows_of(text)
        made[code] = Drawing(width)
        made[code].put(rows, 0, 10)
    return made


def outline(cells):
    """The borders of the filled cells as closed loops, the inside on the right (TrueType)."""

    after = {}
    for x, y in cells:
        # Clockwise around each cell, y upwards; a side shared by two cells is left out.
        for near, start, end in (
            ((x, y + 1), (x, y + 1), (x + 1, y + 1)),
            ((x + 1, y), (x + 1, y + 1), (x + 1, y)),
            ((x, y - 1), (x + 1, y), (x, y)),
            ((x - 1, y), (x, y), (x, y + 1)),
        ):
            if near not in cells:
                after.setdefault(start, []).append(end)
    loops = []
    while after:
        start = min(after)
        here, came, loop = start, None, []
        while True:
            ends = after[here]
            if len(ends) > 1 and came is not None:
                # Two cells touch at one corner only: turn right, so that the loops stay apart.
                dx, dy = here[0] - came[0], here[1] - came[1]
                right = (here[0] + dy, here[1] - dx)
                chosen = right if right in ends else ends[0]
            else:
                chosen = ends[0]
            ends.remove(chosen)
            if not ends:
                del after[here]
            loop.append(here)
            came, here = here, chosen
            if here == start:
                break
        corners = []
        for at, point in enumerate(loop):
            before, behind = loop[at - 1], loop[(at + 1) % len(loop)]
            if (point[0] - before[0]) * (behind[1] - point[1]) != (point[1] - before[1]) * (
                behind[0] - point[0]
            ):
                corners.append(point)
        loops.append(corners)
    return loops


def glyph_bytes(cells):
    if not cells:
        return b""
    loops = [[(x * UNIT, y * UNIT) for x, y in loop] for loop in outline(cells)]
    points = [point for loop in loops for point in loop]
    xs, ys = [x for x, _ in points], [y for _, y in points]
    out = struct.pack(">hhhhh", len(loops), min(xs), min(ys), max(xs), max(ys))
    at = -1
    for loop in loops:
        at += len(loop)
        out += struct.pack(">H", at)
    out += struct.pack(">H", 0)
    flags, dxs, dys, px, py = b"", b"", b"", 0, 0
    for x, y in points:
        dx, dy, flag = x - px, y - py, 1
        if dx == 0:
            flag |= 16
        elif abs(dx) < 256:
            flag |= 2 | (16 if dx > 0 else 0)
            dxs += bytes([abs(dx)])
        else:
            dxs += struct.pack(">h", dx)
        if dy == 0:
            flag |= 32
        elif abs(dy) < 256:
            flag |= 4 | (32 if dy > 0 else 0)
            dys += bytes([abs(dy)])
        else:
            dys += struct.pack(">h", dy)
        flags += bytes([flag])
        px, py = x, y
    out += flags + dxs + dys
    return out + b"\0" * (-len(out) % 4)


def cmap_table(mapping):
    codes = sorted(mapping)
    runs = []
    for code in codes:
        if runs and code == runs[-1][1] + 1 and mapping[code] == mapping[runs[-1][1]] + 1:
            runs[-1][1] = code
        else:
            runs.append([code, code])
    runs.append([0xFFFF, 0xFFFF])
    count = len(runs)
    power = 1
    while power * 2 <= count:
        power *= 2
    entry = power.bit_length() - 1
    ends = b"".join(struct.pack(">H", run[1]) for run in runs)
    starts = b"".join(struct.pack(">H", run[0]) for run in runs)
    deltas = b"".join(
        struct.pack(">H", (mapping.get(run[0], 0) - run[0]) & 0xFFFF if run[0] != 0xFFFF else 1)
        for run in runs
    )
    body = (
        struct.pack(">HHHH", count * 2, power * 2, entry, count * 2 - power * 2)
        + ends + b"\0\0" + starts + deltas + b"\0\0" * count
    )
    sub = struct.pack(">HHH", 4, len(body) + 6, 0) + body
    return struct.pack(">HH", 0, 2) + struct.pack(">HHL", 0, 3, 20) + struct.pack(
        ">HHL", 3, 1, 20
    ) + sub


def name_table():
    texts = {
        0: "Drawn for UCPE, 2026. Every shape is our own.",
        1: "UCPE Arcade",
        2: "Regular",
        3: "UCPE Arcade 1.0",
        4: "UCPE Arcade",
        5: "Version 1.0",
        6: "UCPEArcade-Regular",
    }
    records, data = b"", b""
    for key, text in texts.items():
        raw = text.encode("utf-16-be")
        records += struct.pack(">HHHHHH", 3, 1, 0x409, key, len(raw), len(data))
        data += raw
    return struct.pack(">HHH", 0, len(texts), 6 + len(records)) + records + data


def checksum(data):
    data += b"\0" * (-len(data) % 4)
    return sum(struct.unpack(f">{len(data) // 4}L", data)) & 0xFFFFFFFF


def build():
    made = drawings()
    order = sorted(made)
    glyphs = [b"", b""]  # .notdef (blank) and the space
    advances = [8 * UNIT, 4 * UNIT]
    bearings = [0, 0]
    mapping = {0x20: 1, 0xA0: 1}
    boxes = []
    for code in order:
        drawing = made[code]
        # One row of air on the left, one on the right: letters stand two rows apart.
        cells = {(x + 1, y) for x, y in drawing.cells}
        mapping[code] = len(glyphs)
        glyphs.append(glyph_bytes(cells))
        advances.append((drawing.width + 2) * UNIT)
        bearings.append(min(x for x, _ in cells) * UNIT)
        boxes.append(cells)
    for code in list(mapping):  # small letters look like their capitals
        low = chr(code).lower()
        if len(low) == 1 and ord(low) not in mapping:
            mapping[ord(low)] = mapping[code]
    xs = [x for cells in boxes for x, _ in cells]
    ys = [y for cells in boxes for _, y in cells]
    box = (min(xs) * UNIT, min(ys) * UNIT, (max(xs) + 1) * UNIT, (max(ys) + 1) * UNIT)

    loca, glyf = [0], b""
    for data in glyphs:
        glyf += data
        loca.append(len(glyf))
    points = contours = 0
    for data in glyphs:
        if data:
            loops = struct.unpack(">h", data[:2])[0]
            contours = max(contours, loops)
            points = max(points, struct.unpack(">H", data[8 + 2 * loops : 10 + 2 * loops])[0] + 1)
    up, down = TOP * UNIT, BOTTOM * UNIT
    codes = sorted(mapping)
    tables = {
        b"OS/2": struct.pack(
            ">HhHHHhhhhhhhhhhh10sLLLL4sHHHhhhHHLLhhHHH",
            4, sum(advances) // len(advances), 400, 5, 0,
            512, 512, 0, 128, 512, 512, 0, 384, 64, 320, 0,
            bytes(10), sum(1 << bit for bit in UNICODE_RANGES), 0, 0, 0, b"UCPE", 0x40,
            codes[0], min(codes[-1], 0xFFFF), up, -down, 0, up, down,
            1 | (1 << 8), 0, 10 * UNIT, 10 * UNIT, 0, 0x20, 1,
        ),
        b"cmap": cmap_table(mapping),
        b"glyf": glyf,
        b"head": struct.pack(
            ">LLLLHHQQhhhhHHhhh",
            0x00010000, 0x00010000, 0, 0x5F0F3CF5, 0x000B, EM, 0, 0,
            *box, 0, 8, 2, 1, 0,
        ),
        b"hhea": struct.pack(
            ">LhhhHhhhhhhhhhhhH",
            0x00010000, up, -down, 0, max(advances), min(bearings), 0, box[2],
            1, 0, 0, 0, 0, 0, 0, 0, len(glyphs),
        ),
        b"hmtx": b"".join(
            struct.pack(">Hh", a, b) for a, b in zip(advances, bearings, strict=True)
        ),
        b"loca": b"".join(struct.pack(">L", at) for at in loca),
        b"maxp": struct.pack(
            ">LHHHHHHHHHHHHHH",
            0x00010000, len(glyphs), points, contours, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0,
        ),
        b"name": name_table(),
        b"post": struct.pack(">LLhhLLLLL", 0x00030000, 0, -100, 50, 0, 0, 0, 0, 0),
    }
    return tables, made, len(glyphs)


def sfnt(tables):
    count = len(tables)
    power = 1
    while power * 2 <= count:
        power *= 2
    head = struct.pack(
        ">LHHHH", 0x00010000, count, power * 16, power.bit_length() - 1, (count - power) * 16
    )
    at = 12 + 16 * count
    entries, body = b"", b""
    for tag in sorted(tables):
        data = tables[tag]
        entries += tag + struct.pack(">LLL", checksum(data), at + len(body), len(data))
        body += data + b"\0" * (-len(data) % 4)
    return head + entries + body


def woff(tables):
    whole = sfnt(tables)
    adjust = (0xB1B0AFBA - checksum(whole)) & 0xFFFFFFFF
    fixed = dict(tables)
    fixed[b"head"] = tables[b"head"][:8] + struct.pack(">L", adjust) + tables[b"head"][12:]
    at = 44 + 20 * len(fixed)
    entries, body = b"", b""
    for tag in sorted(fixed):
        data = fixed[tag]
        small = zlib.compress(data, 9)
        kept = small if len(small) < len(data) else data
        entries += tag + struct.pack(
            ">LLLL", at + len(body), len(kept), len(data), checksum(tables[tag])
        )
        body += kept + b"\0" * (-len(kept) % 4)
    total = at + len(body)
    header = b"wOFF" + struct.pack(
        ">LLHHLHHLLLLL", 0x00010000, total, len(fixed), 0, len(whole), 1, 0, 0, 0, 0, 0, 0
    )
    return header + entries + body


def main(arguments):
    target = Path(arguments[0]) if arguments else ASSET
    tables, _drawn, count = build()
    data = woff(tables)
    target.write_text(base64.b64encode(data).decode() + "\n", "ascii")
    print(f"{target.name}: {count} glyphs, {len(data)} bytes as WOFF")


if __name__ == "__main__":
    main(sys.argv[1:])
