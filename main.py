#!/usr/bin/env python3
"""Deterministic procedural Christmas-dinner dog illustration; stdlib only."""
import sys
import os
import struct
import zlib
import binascii
import math

S = 2
W = H = 1024
CW = CH = W * S

# Supersampled RGB canvas.
pixels = bytearray(CW * CH * 3)


def rgb(c):
    return tuple(c)


def blend(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def put(x, y, c):
    if 0 <= x < CW and 0 <= y < CH:
        i = (y * CW + x) * 3
        pixels[i:i + 3] = bytes(c)


def rect(x0, y0, x1, y1, color, outline=None, thick=1):
    x0, y0, x1, y1 = [int(v * S) for v in (x0, y0, x1, y1)]
    x0, x1 = max(0, x0), min(CW, x1)
    y0, y1 = max(0, y0), min(CH, y1)
    if x1 <= x0 or y1 <= y0:
        return
    fillrow = bytes(color) * (x1 - x0)
    border = max(1, int(thick * S)) if outline else 0
    topbottom = bytes(outline) * (x1 - x0) if outline else fillrow
    side = bytes(outline) if outline else None
    for y in range(y0, y1):
        i = (y * CW + x0) * 3
        if outline and (y < y0 + border or y >= y1 - border):
            pixels[i:i + len(topbottom)] = topbottom
        elif outline:
            pixels[i:i + border * 3] = side * min(border, x1 - x0)
            right = max(x0, x1 - border)
            pixels[(y * CW + right) * 3:(y * CW + x1) * 3] = side * (x1 - right)
            left = min(x1, x0 + border)
            if left < right:
                pixels[(y * CW + left) * 3:(y * CW + right) * 3] = fillrow[border * 3:(right - x0) * 3]
        else:
            pixels[i:i + len(fillrow)] = fillrow


def ellipse(cx, cy, rx, ry, color, outline=None, thick=1):
    cx, cy, rx, ry, thick = [int(v * S) for v in (cx, cy, rx, ry, thick)]
    if rx <= 0 or ry <= 0:
        return
    x0, x1 = max(0, cx - rx - thick), min(CW - 1, cx + rx + thick)
    y0, y1 = max(0, cy - ry - thick), min(CH - 1, cy + ry + thick)
    irx, iry = max(1, rx - thick), max(1, ry - thick)
    fillrow = bytes(color)
    out = bytes(outline) if outline else None
    for y in range(y0, y1 + 1):
        dy = (y - cy) / ry
        outer = 1.0 - dy * dy
        if outer < 0:
            continue
        half = int(rx * math.sqrt(outer))
        left, right = max(x0, cx - half), min(x1, cx + half)
        if not out:
            i = (y * CW + left) * 3
            pixels[i:(y * CW + right + 1) * 3] = fillrow * (right - left + 1)
            continue
        inner = 1.0 - ((y - cy) / iry) ** 2
        ih = int(irx * math.sqrt(inner)) if inner > 0 else -1
        il, ir = max(left, cx - ih), min(right, cx + ih)
        i = (y * CW + left) * 3
        pixels[i:(y * CW + right + 1) * 3] = out * (right - left + 1)
        if il <= ir:
            i = (y * CW + il) * 3
            pixels[i:(y * CW + ir + 1) * 3] = fillrow * (ir - il + 1)


def polygon(points, color, outline=None, thick=1):
    pts = [(int(x * S), int(y * S)) for x, y in points]
    minx = max(0, min(x for x, y in pts))
    maxx = min(CW - 1, max(x for x, y in pts))
    miny = max(0, min(y for x, y in pts))
    maxy = min(CH - 1, max(y for x, y in pts))
    for y in range(miny, maxy + 1):
        scan = y + 0.5
        xs = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= scan < y2) or (y2 <= scan < y1):
                xs.append(x1 + (scan - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for j in range(0, len(xs) - 1, 2):
            left = max(minx, int(xs[j]))
            right = min(maxx, int(xs[j + 1]))
            if left <= right:
                i = (y * CW + left) * 3
                pixels[i:(y * CW + right + 1) * 3] = bytes(color) * (right - left + 1)
    if outline:
        for i in range(len(points)):
            line(*points[i], *points[(i + 1) % len(points)], outline, thick)


def line(x1, y1, x2, y2, color, thick=1):
    # Fast rounded stroke by sampling discs along the segment.
    x1, y1, x2, y2 = [v * S for v in (x1, y1, x2, y2)]
    r = max(1, int(thick * S / 2))
    dx, dy = x2 - x1, y2 - y1
    steps = max(1, int(max(abs(dx), abs(dy))))
    c = bytes(color)
    rr = r * r
    for i in range(steps + 1):
        x = int(x1 + dx * i / steps)
        y = int(y1 + dy * i / steps)
        for yy in range(max(0, y - r), min(CH, y + r + 1)):
            for xx in range(max(0, x - r), min(CW, x + r + 1)):
                if (xx - x) ** 2 + (yy - y) ** 2 <= rr:
                    put(xx, yy, color)


def gradient():
    top, bottom = (20, 48, 48), (111, 49, 43)
    for y in range(CH):
        t = y / (CH - 1)
        base = tuple(int(a + (b - a) * t) for a, b in zip(top, bottom))
        # Precompute each x's soft glow once per row; write contiguous RGB data.
        row = bytearray(CW * 3)
        for x in range(CW):
            dx = (x / S - 495) / 560
            dy = (y / S - 470) / 540
            glow = max(0, 1 - dx * dx - dy * dy) * 0.12
            i = x * 3
            row[i] = int(base[0] + (219 - base[0]) * glow)
            row[i + 1] = int(base[1] + (126 - base[1]) * glow)
            row[i + 2] = int(base[2] + (61 - base[2]) * glow)
        pixels[y * CW * 3:(y + 1) * CW * 3] = row


def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            i0 = ((2 * y) * CW + 2 * x) * 3
            i1 = i0 + 3
            i2 = i0 + CW * 3
            i3 = i2 + 3
            o = (y * W + x) * 3
            for k in range(3):
                out[o + k] = (pixels[i0 + k] + pixels[i1 + k] +
                              pixels[i2 + k] + pixels[i3 + k]) // 4
    return out


def png_write(path, data):
    def chunk(tag, payload):
        return (struct.pack(">I", len(payload)) + tag + payload +
                struct.pack(">I", binascii.crc32(tag + payload) & 0xffffffff))
    raw = b"".join(b"\0" + data[y * W * 3:(y + 1) * W * 3] for y in range(H))
    blob = (b"\x89PNG\r\n\x1a\n" +
            chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(raw, 9)) +
            chunk(b"IEND", b""))
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    with open(path, "wb") as f:
        f.write(blob)


# Small hand-drawn block alphabet; each glyph uses a 5x7 grid.
FONT = {
    "I": ["111", "010", "010", "010", "010", "010", "111"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    " ": ["0", "0", "0", "0", "0", "0", "0"],
    ".": ["0", "0", "0", "0", "0", "1", "1"],
}


def text_block(text, x, y, scale, color):
    for ch in text:
        glyph = FONT[ch]
        width = len(glyph[0])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    rect(x + gx * scale, y + gy * scale,
                         x + (gx + 1) * scale, y + (gy + 1) * scale, color)
        x += (width + 1) * scale


def draw():
    gradient()

    ink = (39, 27, 30)
    cream = (255, 225, 159)
    gold = (229, 164, 76)
    fur = (191, 112, 57)
    fur_hi = (225, 150, 79)
    fur_dark = (127, 67, 43)
    white = (255, 248, 222)
    red = (173, 43, 48)
    green = (31, 102, 69)

    # Wall trim and warm framed window.
    rect(0, 746, 1024, 767, (53, 35, 35))
    rect(0, 767, 1024, 1024, (81, 39, 40))
    rect(55, 108, 261, 315, (244, 173, 100))
    rect(67, 120, 249, 303, (39, 66, 68))
    rect(151, 120, 162, 303, (213, 166, 103))
    rect(67, 204, 249, 215, (213, 166, 103))
    # Snow outside.
    for x, y, r in [(88, 155, 4), (211, 174, 5), (114, 258, 3), (226, 137, 3)]:
        ellipse(x, y, r, r, white)

    # Tree silhouette, right background.
    polygon([(760, 449), (844, 210), (891, 317), (930, 131),
             (986, 332), (1007, 442), (1020, 478), (751, 478)], green, ink, 7)
    rect(869, 451, 922, 561, (103, 60, 38), ink, 4) if False else rect(869, 451, 922, 561, (103, 60, 38))
    # Tree garland and oversized ornaments.
    for pts in [[(791, 398), (853, 369), (918, 386), (982, 350)],
                [(777, 443), (852, 416), (920, 431), (1007, 395)],
                [(817, 328), (867, 304), (926, 326), (967, 302)]]:
        for i in range(len(pts) - 1):
            line(*pts[i], *pts[i + 1], (246, 192, 88), 5)
    for x, y, c in [(845, 385, red), (918, 400, (244, 190, 70)),
                    (972, 363, (75, 149, 180)), (877, 327, red),
                    (949, 311, (245, 197, 74)), (809, 425, (245, 197, 74))]:
        ellipse(x, y, 13, 16, c, ink, 3)
        ellipse(x - 4, y - 5, 4, 5, (255, 234, 166))

    # Table behind the scene.
    polygon([(596, 521), (1008, 501), (1024, 687), (578, 703)], (105, 48, 40), ink, 8)
    line(623, 552, 1004, 536, (193, 103, 62), 8)
    # Broken plate and shards on table.
    ellipse(913, 597, 88, 40, (227, 217, 189), ink, 7)
    ellipse(913, 597, 58, 23, (164, 148, 119), (246, 228, 196), 4)
    polygon([(837, 594), (806, 574), (831, 621)], (247, 238, 212), ink, 4)
    polygon([(988, 592), (1018, 567), (1001, 621)], (247, 238, 212), ink, 4)
    # Tipped wineglass and spilling wine.
    polygon([(716, 525), (777, 551), (759, 593), (699, 570)], (183, 207, 202), ink, 5)
    line(733, 567, 709, 629, (222, 226, 203), 6)
    line(690, 629, 727, 638, (222, 226, 203), 5)
    ellipse(765, 590, 43, 11, (117, 34, 49))
    # Scattered dinner bits on table.
    for x, y, c in [(800, 539, (90, 142, 53)), (828, 560, (218, 84, 41)),
                    (968, 550, (83, 133, 55)), (1002, 628, (223, 111, 45))]:
        ellipse(x, y, 10, 7, c, ink, 2)

    # Dog shadow.
    ellipse(420, 816, 304, 88, (51, 29, 33))
    # Big seated body and chest.
    ellipse(415, 666, 249, 265, fur, ink, 10)
    ellipse(408, 700, 154, 213, fur_hi)
    ellipse(346, 828, 151, 75, fur_dark, ink, 6)
    ellipse(495, 830, 140, 73, fur_dark, ink, 6)
    # Front legs.
    polygon([(276, 593), (382, 600), (386, 826), (317, 861), (265, 828)], fur, ink, 8)
    polygon([(433, 594), (536, 583), (566, 813), (527, 846), (458, 824)], fur, ink, 8)
    # Paw pads/toes.
    for x, y in [(304, 826), (339, 839), (372, 827), (482, 813), (518, 828), (548, 808)]:
        ellipse(x, y, 17, 11, fur_hi, ink, 3)

    # Ears folded back, behind face.
    ellipse(300, 346, 83, 138, fur_dark, ink, 8)
    ellipse(602, 344, 89, 139, fur_dark, ink, 8)
    ellipse(299, 351, 49, 91, (115, 53, 47))
    ellipse(602, 351, 51, 91, (115, 53, 47))
    # Head, cheeks, muzzle.
    ellipse(451, 391, 221, 201, fur, ink, 10)
    ellipse(382, 459, 120, 100, fur_hi)
    ellipse(541, 463, 117, 101, fur_hi)
    # Tuft and forehead blaze.
    polygon([(371, 244), (406, 195), (421, 242), (458, 197),
             (477, 246), (516, 206), (530, 265), (406, 285)], fur_hi, ink, 6)
    ellipse(457, 303, 61, 31, (241, 194, 118))
    # Eyebrows: high and asymmetrical.
    line(320, 315, 404, 290, ink, 15)
    line(490, 286, 574, 318, ink, 15)
    line(330, 308, 393, 294, (239, 177, 100), 5)
    line(501, 293, 563, 315, (239, 177, 100), 5)

    # Huge whites, slightly asymmetric.
    ellipse(373, 367, 78, 76, white, ink, 8)
    ellipse(529, 369, 73, 78, white, ink, 8)
    # Darting pupils looking toward the roast, then viewer.
    ellipse(398, 378, 34, 40, (66, 125, 139), ink, 4)
    ellipse(553, 379, 32, 41, (66, 125, 139), ink, 4)
    ellipse(407, 382, 18, 27, ink)
    ellipse(562, 382, 17, 27, ink)
    ellipse(414, 369, 8, 9, white)
    ellipse(569, 370, 7, 8, white)
    # Nervous lower lid creases.
    line(309, 410, 352, 430, fur_dark, 5)
    line(553, 431, 602, 409, fur_dark, 5)

    # Muzzle and nose.
    ellipse(459, 474, 111, 69, (241, 190, 127), ink, 6)
    ellipse(459, 442, 42, 31, ink)
    ellipse(446, 432, 11, 7, (255, 225, 199))
    ellipse(479, 433, 7, 5, (255, 225, 199))
    # Crooked toothy guilty grin.
    line(389, 495, 441, 520, ink, 8)
    line(441, 520, 511, 494, ink, 8)
    polygon([(414, 505), (448, 518), (441, 536), (419, 528)], white, ink, 2)
    polygon([(473, 514), (495, 502), (488, 521), (471, 528)], white, ink, 2)
    # Tongue peeking out, absurdly unhelpful.
    ellipse(461, 540, 30, 14, (201, 81, 91), ink, 3)
    line(461, 534, 463, 545, (242, 135, 135), 2)

    # Sweat drops and startled action marks.
    ellipse(635, 343, 12, 20, (116, 205, 222), (38, 101, 121), 3)
    ellipse(636, 337, 4, 5, white)
    ellipse(281, 404, 9, 15, (116, 205, 222), (38, 101, 121), 3)
    line(270, 274, 245, 251, cream, 5)
    line(621, 247, 645, 225, cream, 5)
    line(649, 294, 678, 288, cream, 5)



    # Foreground rug.
    ellipse(504, 924, 465, 112, (147, 56, 49), (61, 34, 37), 8)
    ellipse(504, 924, 421, 76, (180, 76, 57), (224, 143, 78), 4)
    # Rug fringe.
    for x in range(121, 890, 41):
        line(x, 1008, x - 10, 1022, (230, 172, 94), 4)

    # Gravy spill under roast and dragged pawprints.
    ellipse(774, 823, 163, 61, (116, 60, 36), (55, 35, 32), 5)
    ellipse(812, 801, 78, 31, (166, 91, 46))
    # Pawprint trail from dinner to dog.
    for x, y, scale in [(752, 860, 1.0), (666, 893, 0.88), (582, 907, 0.78), (515, 892, 0.72)]:
        ellipse(x, y, 20 * scale, 14 * scale, (93, 47, 33))
        for tx, ty in [(-17, -18), (0, -24), (17, -18)]:
            ellipse(x + tx * scale, y + ty * scale, 8 * scale, 7 * scale, (93, 47, 33))

    # Toppled platter, angled and prominent.
    polygon([(598, 756), (947, 711), (1004, 809), (646, 859)],
            (238, 227, 199), ink, 9)
    polygon([(630, 763), (944, 730), (974, 794), (659, 829)],
            (182, 164, 130), (255, 245, 216), 4)

    # Roast turkey, big glossy golden body.
    ellipse(805, 742, 141, 79, (177, 77, 36), ink, 8)
    ellipse(800, 727, 132, 69, (207, 105, 44), (99, 48, 33), 5)
    ellipse(778, 708, 91, 40, (234, 149, 65))
    ellipse(760, 695, 39, 14, (255, 193, 103))
    # Roast scoring and gravy sheen.
    for x, y in [(751, 735), (805, 752), (860, 716)]:
        line(x, y, x + 21, y - 9, (145, 60, 33), 4)
    ellipse(854, 683, 26, 9, (255, 205, 116))
    # Drumstick bones sticking out.
    ellipse(913, 729, 48, 25, (184, 80, 40), ink, 5)
    line(947, 725, 982, 708, (244, 222, 185), 13)
    ellipse(987, 703, 13, 12, (255, 243, 213), ink, 3)
    ellipse(979, 714, 11, 10, (255, 243, 213), ink, 3)
    # second chewed bone.
    line(679, 689, 720, 669, (248, 230, 194), 13)
    ellipse(671, 686, 13, 13, (255, 244, 216), ink, 3)
    ellipse(727, 665, 13, 12, (255, 244, 216), ink, 3)

    # The guilty paw is unmistakably planted on the turkey.
    polygon([(559, 604), (641, 589), (701, 641), (748, 681),
             (739, 713), (698, 716), (660, 684), (623, 673),
             (580, 650)], fur, ink, 8)
    ellipse(691, 664, 38, 28, fur_hi, ink, 5)
    for x, y in [(715, 670), (733, 683), (713, 693)]:
        ellipse(x, y, 10, 8, fur_hi, ink, 3)
    # Crushed turkey indentation under paw.
    line(736, 694, 771, 702, (116, 51, 34), 5)
    little_gravy = [(735, 716), (752, 724), (774, 712), (785, 737),
                    (757, 748), (730, 741)]
    polygon(little_gravy, (116, 60, 36))

    # Flying peas, carrots and plate shards emphasize the topple.
    for x, y in [(603, 735), (630, 700), (580, 779), (937, 851), (530, 868)]:
        ellipse(x, y, 9, 8, (84, 143, 52), ink, 2)
    for x, y, angle in [(625, 798, 0), (956, 762, 0), (571, 838, 0), (887, 857, 0)]:
        polygon([(x - 13, y - 5), (x + 10, y - 9), (x + 15, y + 4), (x - 8, y + 8)],
                (232, 110, 48), ink, 2)
    polygon([(582, 706), (552, 684), (574, 731)], (244, 232, 208), ink, 4)
    polygon([(971, 682), (1001, 661), (987, 704)], (244, 232, 208), ink, 4)


    # Small gold glints add a little sparkle to the tree.
    for x, y in [(790, 210), (880, 160), (950, 300), (760, 330)]:
        ellipse(x, y, 4, 4, (244, 204, 88))
    # Soft grounding shadow beneath the platter.
    ellipse(800, 858, 150, 20, (70, 35, 30))

    # Caption plaque with clean, hand-built block letters.
    rect(53, 55, 455, 116, (35, 31, 35))
    rect(59, 61, 449, 110, (250, 226, 175), ink, 4)
    text_block("IT WAS THE CAT.", 79, 76, 4, (46, 37, 37))

    # Tiny glints on eyes and ornaments.
    ellipse(354, 342, 8, 9, white)
    ellipse(515, 343, 7, 8, white)

    # Longer, drooping hound ears frame the cheeks and make the silhouette
    # unmistakably canine.
    polygon([(271, 326), (242, 358), (238, 441), (267, 517),
             (294, 546), (311, 516), (296, 455), (302, 392)],
            fur_dark, ink, 7)
    polygon([(623, 325), (657, 357), (671, 431), (650, 505),
             (621, 539), (602, 513), (616, 446), (606, 385)],
            fur_dark, ink, 7)
    polygon([(263, 379), (255, 432), (273, 493), (285, 508),
             (282, 445)], (111, 48, 46))
    polygon([(636, 378), (651, 429), (640, 491), (627, 507),
             (630, 444)], (111, 48, 46))

    # Wagging tail pokes out behind the seated body.

    # Round out the blocky legs with curved outer edges, and give the dog
    # clearly visible paws and a pale chest blaze.
    ellipse(322, 704, 89, 149, fur, ink, 7)
    ellipse(502, 699, 82, 146, fur, ink, 7)
    polygon([(378, 589), (439, 587), (470, 770), (455, 824),
             (402, 821), (390, 725)], (245, 208, 153), ink, 4)
    ellipse(328, 819, 68, 39, fur, ink, 6)
    ellipse(502, 818, 69, 38, fur, ink, 6)
    for x, y in [(286, 829), (315, 840), (345, 837), (366, 824),
                 (462, 830), (490, 840), (521, 836), (548, 823)]:
        ellipse(x, y, 13, 9, fur_hi, ink, 3)

    # Re-shape the roast into a tilted, plump bird with raised drumsticks,
    # browned skin and a clearly fallen carving slice.
    ellipse(814, 742, 150, 91, (131, 54, 33), ink, 7)
    ellipse(805, 723, 141, 82, (171, 75, 37), ink, 6)
    ellipse(798, 710, 127, 73, (194, 91, 41), (96, 43, 31), 5)
    ellipse(783, 695, 92, 46, (226, 139, 61))
    ellipse(751, 682, 42, 19, (244, 174, 82))
    # Crispy skin bands and glossy highlights.
    line(720, 717, 763, 735, (116, 48, 31), 6)
    line(797, 747, 846, 756, (116, 48, 31), 5)
    line(845, 700, 877, 690, (116, 48, 31), 5)
    ellipse(844, 671, 25, 9, (255, 204, 117))
    # Two drumsticks point upward, each ending in a white bone knob.
    polygon([(710, 691), (690, 665), (671, 628), (686, 611),
             (713, 632), (737, 674)], (178, 78, 38), ink, 5)
    line(679, 628, 661, 610, (246, 229, 193), 12)
    ellipse(654, 604, 13, 12, white, ink, 3)
    ellipse(665, 614, 11, 11, white, ink, 3)
    polygon([(894, 704), (918, 675), (941, 638), (962, 641),
             (966, 668), (930, 712)], (176, 76, 37), ink, 5)
    line(950, 650, 968, 630, (246, 229, 193), 12)
    ellipse(973, 621, 13, 12, white, ink, 3)
    ellipse(961, 628, 11, 11, white, ink, 3)
    # Missing bite and fallen slice beside the bird.
    polygon([(772, 667), (801, 675), (814, 693), (799, 708),
             (768, 700), (755, 683)], (245, 194, 113), ink, 4)
    polygon([(639, 807), (674, 788), (705, 799), (693, 827),
             (662, 835)], (203, 112, 51), ink, 4)
    line(653, 812, 686, 801, (255, 205, 125), 4)
    # Gravy pool pouring over the tipped platter.
    polygon([(689, 806), (733, 796), (774, 808), (809, 830),
             (795, 852), (745, 850), (711, 838)], (112, 52, 34), ink, 4)
    ellipse(726, 838, 12, 17, (112, 52, 34))
    ellipse(752, 850, 8, 12, (112, 52, 34))

    # Paw enlarged over the roast, with toe pads and dangling gravy drops.
    polygon([(566, 603), (620, 591), (668, 613), (705, 650),
             (751, 677), (767, 701), (749, 722), (714, 713),
             (676, 687), (632, 668), (588, 646)],
            fur, ink, 8)
    ellipse(712, 683, 48, 32, fur_hi, ink, 5)
    for x, y in [(742, 678), (755, 690), (744, 704)]:
        ellipse(x, y, 12, 9, fur_hi, ink, 3)
    ellipse(753, 724, 7, 11, (112, 52, 34), ink, 2)
    ellipse(768, 732, 5, 8, (112, 52, 34))

    # Cover the old cheek-crossing strands with clean fur colour.

    # Give the hat a softer folded crown and a drooping pompom.
    polygon([(347, 229), (361, 150), (415, 173), (479, 215),
             (552, 184), (536, 224), (476, 250), (406, 248)],
            (192, 43, 48), ink, 5)
    line(365, 157, 426, 186, (241, 102, 82), 7)
    line(426, 186, 478, 221, (241, 102, 82), 7)
    polygon([(532, 222), (557, 213), (575, 181), (590, 193),
             (581, 230), (555, 246)], white, ink, 4)
    ellipse(585, 193, 20, 22, white, ink, 4)

    # More dinner debris and a clearly knocked-over candle.
    polygon([(612, 525), (642, 510), (650, 566), (638, 605),
             (622, 596)], (231, 211, 174), ink, 4)
    ellipse(631, 511, 8, 13, (255, 164, 58), ink, 2)
    polygon([(627, 556), (699, 579), (688, 600), (615, 580)],
            (122, 31, 43), ink, 3)
    polygon([(596, 817), (622, 804), (639, 826), (612, 840)],
            (246, 234, 207), ink, 4)
    polygon([(944, 811), (968, 799), (987, 822), (961, 837)],
            (246, 234, 207), ink, 4)
    for x, y in [(584, 746), (622, 772), (945, 866), (982, 748), (861, 829)]:
        ellipse(x, y, 12, 10, (75, 133, 49), ink, 3)
    for x, y in [(605, 728), (917, 837), (553, 805), (982, 878)]:
        polygon([(x - 15, y - 6), (x + 10, y - 11),
                 (x + 16, y + 5), (x - 9, y + 9)], (224, 96, 42), ink, 3)

    # Cover the disc-like neck tinsel and replace it with a restrained
    # low chest garland.

    # Remove the stray orange wedge over the right cheek/ear.


    # A single roast silhouette covers the stacked pie shapes: plump,
    # tapered toward the raised drumsticks, with browned skin.
    polygon([(664, 738), (672, 709), (697, 686), (731, 674),
             (761, 654), (795, 651), (827, 667), (860, 669),
             (895, 691), (918, 718), (923, 750), (906, 776),
             (873, 793), (824, 802), (770, 797), (718, 782),
             (684, 764)], (139, 57, 34), ink, 7)
    polygon([(676, 735), (685, 711), (710, 694), (744, 684),
             (770, 667), (799, 667), (827, 680), (858, 682),
             (890, 701), (909, 725), (909, 749), (890, 768),
             (857, 780), (814, 786), (771, 781), (726, 768),
             (696, 755)], (190, 86, 39), (94, 42, 30), 4)
    # Dark crispy crown and warm fat glints.
    polygon([(700, 710), (723, 692), (758, 682), (786, 670),
             (817, 681), (848, 680), (879, 701), (866, 715),
             (829, 706), (798, 713), (762, 705), (731, 718)],
            (224, 137, 58))
    ellipse(755, 690, 28, 9, (255, 202, 112))
    ellipse(842, 696, 23, 8, (245, 177, 81))
    # Raised drumstick joints and ivory bone ends, angled outward.
    ellipse(700, 687, 35, 23, (168, 70, 35), ink, 4)
    line(682, 675, 658, 650, (245, 228, 194), 11)
    ellipse(650, 644, 12, 11, white, ink, 3)
    ellipse(660, 653, 10, 10, white, ink, 3)
    ellipse(887, 693, 35, 23, (164, 68, 34), ink, 4)
    line(911, 678, 936, 650, (245, 228, 194), 11)
    ellipse(942, 643, 12, 11, white, ink, 3)
    ellipse(932, 653, 10, 10, white, ink, 3)
    # Bite notch at the roast's edge and a fallen slice.
    ellipse(911, 736, 19, 22, (104, 48, 39))
    polygon([(621, 801), (650, 785), (678, 794), (688, 812),
             (671, 829), (640, 824)], (218, 125, 56), ink, 4)
    line(639, 808, 670, 798, (255, 205, 124), 4)
    # Gravy runs down the bird's front into a spill.
    polygon([(735, 765), (746, 771), (742, 799), (733, 810),
             (725, 800)], (106, 49, 32))
    polygon([(805, 780), (816, 786), (811, 812), (800, 818),
             (796, 805)], (106, 49, 32))
    ellipse(779, 824, 67, 18, (106, 49, 32), ink, 3)

    # Replant an enlarged paw clearly on top of the roast.
    polygon([(566, 603), (620, 591), (668, 613), (705, 650),
             (751, 677), (767, 701), (749, 722), (714, 713),
             (676, 687), (632, 668), (588, 646)],
            fur, ink, 8)
    ellipse(713, 683, 52, 35, fur_hi, ink, 5)
    for x, y in [(742, 678), (757, 689), (745, 704)]:
        ellipse(x, y, 12, 9, fur_hi, ink, 3)
    ellipse(754, 724, 7, 11, (106, 49, 32), ink, 2)
    ellipse(769, 733, 5, 8, (106, 49, 32))

def main():
    draw()
    result = downsample()
    path = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    png_write(path, result)


if __name__ == "__main__":
    main()
