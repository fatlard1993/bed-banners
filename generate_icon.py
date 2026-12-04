#!/usr/bin/env python3
"""Generate Bed Banners' mod menu icon: a lime bed wearing a creeper face.

A vanilla bed seen from above and in front of its foot: the mattress top (head
block over foot block, foreshortened), then the foot end with its two front
legs, all from the vanilla bed textures. Over the blanket, the vanilla creeper
banner pattern in black dye, stretched the way the mod stretches it: its top at
the pillow's edge, running to the foot. A dark outline round the bed so it
holds on any ground. Source pixels are read straight out of the vanilla
Minecraft jar and scaled nearest neighbour, never smoothed.

Pure stdlib PNG reader and writer (zlib + struct) so it runs without Pillow, the
same script generated art approach as the rest of the suite. Deterministic:
re-running produces identical bytes.

Usage: python3 generate_icon.py [path/to/minecraft.jar]
"""

import glob
import os
import struct
import sys
import zipfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "src/main/resources/assets/bed-banners-justfatlard/icon.png")

CLEAR = (0, 0, 0, 0)
_JAR = None


def minecraft_version():
    """The version this mod targets, so the sprite is cut from the same jar the
    mod is built against rather than whatever happens to be cached."""
    path = os.path.join(HERE, "gradle.properties")
    if not os.path.exists(path):
        return None
    for line in open(path):
        key, sep, value = line.partition("=")
        if sep and key.strip() == "minecraft_version":
            return value.strip()
    return None


def find_jar():
    """Loom caches the remapped Minecraft jars after a build; that is where the
    vanilla art comes from. Override with an argument or $MINECRAFT_JAR."""
    global _JAR
    if _JAR:
        return _JAR
    if len(sys.argv) > 1:
        _JAR = sys.argv[1]
        return _JAR
    if os.environ.get("MINECRAFT_JAR"):
        _JAR = os.environ["MINECRAFT_JAR"]
        return _JAR
    cache = os.path.expanduser("~/.gradle/caches/fabric-loom")
    names = ("minecraft-merged.jar", "minecraft-client.jar")
    found = []
    version = minecraft_version()
    if version:
        for name in names:
            found += glob.glob(os.path.join(cache, version, name))
    if not found:
        for name in names:
            found += glob.glob(os.path.join(cache, "*", name))
    if not found:
        sys.exit("no cached Minecraft jar found: build the mod once, "
                 "or pass a jar path as the first argument")
    _JAR = max(found, key=os.path.getmtime)
    return _JAR


def vanilla(name):
    """Read assets/minecraft/textures/<name> out of the vanilla jar."""
    with zipfile.ZipFile(find_jar()) as jar:
        return decode_png(jar.read("assets/minecraft/textures/" + name))


def decode_png(data):
    """Minimal PNG reader: no interlacing, every colour type and bit depth
    vanilla actually ships. Returns rows of RGBA tuples."""
    pos = 8
    idat = b""
    width = height = depth = ctype = None
    palette = trns = None
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        tag = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if tag == b"IHDR":
            width, height, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", body)
            assert interlace == 0, "interlaced PNG not supported"
        elif tag == b"PLTE":
            palette = body
        elif tag == b"tRNS":
            trns = body
        elif tag == b"IDAT":
            idat += body
        elif tag == b"IEND":
            break

    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    stride = (width * channels * depth + 7) // 8
    step = max(1, (channels * depth) // 8)
    raw = zlib.decompress(idat)
    out = bytearray(stride * height)
    prev = bytearray(stride)
    p = 0
    for y in range(height):
        filt = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if filt == 1:
            for i in range(step, stride):
                line[i] = (line[i] + line[i - step]) & 0xFF
        elif filt == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif filt == 3:
            for i in range(stride):
                a = line[i - step] if i >= step else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif filt == 4:
            for i in range(stride):
                a = line[i - step] if i >= step else 0
                b = prev[i]
                c = prev[i - step] if i >= step else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 0xFF
        out[y * stride:(y + 1) * stride] = line
        prev = line

    pixels = []
    if depth < 8:
        per = 8 // depth
        mask = (1 << depth) - 1
        for y in range(height):
            base = y * stride
            row = []
            for x in range(width):
                i = x * channels
                value = (out[base + i // per] >> (8 - depth * (i % per + 1))) & mask
                if ctype == 3:
                    r, g, b = palette[value * 3:value * 3 + 3]
                    a = trns[value] if trns and value < len(trns) else 255
                    row.append((r, g, b, a))
                else:
                    v = value * 255 // mask
                    row.append((v, v, v, 255))
            pixels.append(row)
        return pixels

    for y in range(height):
        base = y * stride
        row = []
        for x in range(width):
            i = base + x * channels
            if ctype == 6:
                row.append(tuple(out[i:i + 4]))
            elif ctype == 2:
                row.append((out[i], out[i + 1], out[i + 2], 255))
            elif ctype == 4:
                row.append((out[i], out[i], out[i], out[i + 1]))
            elif ctype == 0:
                row.append((out[i], out[i], out[i], 255))
            else:
                r, g, b = palette[out[i] * 3:out[i] * 3 + 3]
                a = trns[out[i]] if trns and out[i] < len(trns) else 255
                row.append((r, g, b, a))
        pixels.append(row)
    return pixels


def write_png(path, pixels):
    """pixels: rows of RGBA tuples."""
    height = len(pixels)
    width = len(pixels[0])
    raw = b"".join(b"\x00" + b"".join(bytes(px) for px in row) for row in pixels)

    def chunk(tag, body):
        c = tag + body
        return struct.pack(">I", len(body)) + c + struct.pack(">I", zlib.crc32(c))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    print("wrote %s (%dx%d)" % (path, width, height))


def scale(pixels, n):
    """Nearest neighbour only: these are pixel textures, never smooth them."""
    return [[px for px in row for _ in range(n)] for row in pixels for _ in range(n)]



def stamp(sprite, art, left, top):
    """Lay art onto the sprite at (left, top); transparent source pixels leave
    the sprite alone."""
    for y, row in enumerate(art):
        for x, px in enumerate(row):
            if px[3] and 0 <= top + y < len(sprite) and 0 <= left + x < len(sprite[0]):
                sprite[top + y][left + x] = px
    return sprite


def crop(pixels, left, top, width, height):
    return [row[left:left + width] for row in pixels[top:top + height]]


def shade(px, factor):
    """Darken (or brighten) a pixel, alpha untouched."""
    return tuple(min(255, int(c * factor)) for c in px[:3]) + (px[3],)




# Dye colours, as vanilla's DyeColor texture diffuse colours.
DYES = {
    "black": (0x1D, 0x1D, 0x21),
}

# The blanket on the mattress top, per BedBlanket: the pattern's top sits at
# the pillow's edge, six pixels into the head block, and runs to the foot.
PILLOW = 6
BED_LONG = 32


def lum(px):
    return 0.299 * px[0] + 0.587 * px[1] + 0.114 * px[2]


def bed_top(colour):
    """The mattress seen from straight above: head block over foot block, the
    pillow at the top."""
    return vanilla("block/%s_bed_head_up.png" % colour) + vanilla("block/%s_bed_foot_up.png" % colour)


def weave(top, rows, pattern, dye):
    """Lay a banner pattern over the blanket part of a mattress top whose rows
    are `rows` (the source row each drawn row came from, so a foreshortened top
    still samples the banner at the right place). The banner's front face, the
    20x40 region at (1, 1) of the pattern sheet, is stretched over the blanket
    the way the mod stretches it, tinted by the dye and keeping the wool's own
    shading underneath."""
    sheet = vanilla("entity/banner/%s.png" % pattern)
    blanket = [top[y][x] for y in range(len(top)) for x in range(16) if rows[y] >= PILLOW]
    mean = sum(lum(px) for px in blanket) / len(blanket)
    span = BED_LONG - PILLOW
    for y, src in enumerate(rows):
        if src < PILLOW:
            continue
        v = 1 + int((src - PILLOW + 0.5) * 40 / span)
        for x in range(16):
            u = 1 + int((x + 0.5) * 20 / 16)
            p = sheet[v][u]
            if not p[3]:
                continue
            under = top[y][x]
            k = (lum(under) / mean) * (p[0] / 255)
            ink = [max(0, min(255, int(c * k))) for c in dye]
            # Vanilla draws a few of a pattern's pixels at three-quarter alpha;
            # at icon size that only greys the design, so anything over half
            # is full ink, and the faint edges stay faint.
            a = 1 if p[3] >= 128 else p[3] / 255
            top[y][x] = tuple(int(round(i * a + u * (1 - a))) for i, u in zip(ink, under)) + (255,)
    return top


def foreshorten(top, depth):
    """Keep `depth` evenly spaced rows of a 32-row top: the mattress seen from
    above and in front instead of straight down."""
    rows = [int((j + 0.5) * len(top) / depth) for j in range(depth)]
    return [list(top[r]) for r in rows], rows


def foot_end(colour):
    """The mattress's foot face and the two front legs, from the foot block's
    south texture as the bed model maps it: the side at rows 7 to 12, the legs
    the bottom three rows of each corner."""
    south = vanilla("block/%s_bed_foot_south.png" % colour)
    face = [list(row) for row in south[7:13]]
    legs = [[CLEAR] * 16 for _ in range(3)]
    for y in range(3):
        for x in list(range(0, 3)) + list(range(13, 16)):
            legs[y][x] = south[13 + y][x]
    return face + legs


def outline(sprite, colour=(24, 18, 14, 255)):
    """One dark pixel round the silhouette, so it holds against any ground."""
    h, w = len(sprite), len(sprite[0])
    out = [list(row) for row in sprite]
    for y in range(h):
        for x in range(w):
            if sprite[y][x][3]:
                continue
            for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
                yy, xx = y + dy, x + dx
                if 0 <= yy < h and 0 <= xx < w and sprite[yy][xx][3]:
                    out[y][x] = colour
                    break
    return out


def pad(sprite, w, h):
    """Centre a sprite on a clear w x h canvas."""
    canvas = blank_wh(w, h)
    return stamp(canvas, sprite, (w - len(sprite[0])) // 2, (h - len(sprite)) // 2)


def blank_wh(w, h):
    return [[CLEAR] * w for _ in range(h)]



BED = "lime"
PATTERN = "creeper"
DYE = "black"
DEPTH = 21     # rows the 32-row mattress top keeps, seen from above the foot
SCALE = 4      # 32 texels x 4 = 128


def build_icon():
    top, rows = foreshorten(bed_top(BED), DEPTH)
    weave(top, rows, PATTERN, DYES[DYE])
    bed = top + foot_end(BED)
    canvas = blank_wh(32, 32)
    stamp(canvas, bed, (32 - 16) // 2, (32 - len(bed)) // 2)
    return scale(outline(canvas), SCALE)


if __name__ == "__main__":
    icon = build_icon()
    assert len(icon) == 128 and len(icon[0]) == 128, "mod menu icons are 128x128"
    write_png(OUT, icon)
