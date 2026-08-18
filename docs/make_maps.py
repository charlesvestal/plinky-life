#!/usr/bin/env python3
"""Generate the pad maps used by docs/manual.md.

The layout tables here mirror src/panel.cpp. Keeping the maps generated rather
than hand-drawn is the point: a manual that drifts from the panel is worse than
no manual, and the drift is invisible until someone presses the wrong pad.

    python3 docs/make_maps.py
"""

import os

CELL = 34
GAP = 4
PAD = 26
LABEL_W = 250
BG = "#0b0b0e"
GRID_OFF = "#17171c"
TEXT = "#c9c9d4"
DIM = "#71717f"

V = ["#e03c3c", "#3fd45a", "#4b6bf5", "#e8a72a"]          # voice 1-4
V_DIM = ["#4a1414", "#12401b", "#151d4d", "#4a3508"]
ACTION = "#18a8bf"
DANGER = "#c62b12"
MODIFIER = "#c81ea0"
PLAY = "#1fd455"
STOP = "#d4341a"
CELL_ON = "#b4b4b4"
TRIGGER = "#ee00ee"       # the cell a voice just took
CELL_OFF = "#1c1c22"

MOD_X, STOP_X, PLAY_X, ROW = 13, 14, 15, 15

PARAM_ROWS = [
    (1, 4, "VOICE", "which voice you are editing"),
    (3, 12, "RATE", "32nd → 8 bars"),
    (5, 11, "PICK", "which cell it plays"),
    (7, 4, "ORDER", "fwd / rev / ping / rand"),
    (9, 15, "PITCH", "-7 .. +7, centre = 0"),
    (11, 10, "LENGTH", "10% .. 100% of the step"),
    (13, 11, "ACCENT", "crowded cells hit harder"),
]

LOAD_X, SOUND_X, SOUND_Y = 0, 1, 15   # load a preset / edit this voice's sound
PLY_X = 3                             # play this voice by hand (NOT the transport
                                      # play pad, which is PLAY_X at 15)
NAV = [(0, 'LD', '#4a3c8f'), (1, 'SND', '#18a8bf'),
       (2, 'SET', '#c86400'), (3, 'PLY', '#00a83f')]   # row 15 nav strip

CHANCE_ROWS = [
    (1, 4, "VOICE", "which voice you are editing"),
    (3, 11, "CHANCE", "lone cells get skipped"),
    (5, 11, "RATCHET", "crowding adds repeats"),
    (7, 11, "TIE", "survivors hold instead"),
    (9, 11, "EVERY", "play every 2nd/3rd/4th pass"),
    (11, 16, "CHAN", "MIDI channel 1-16"),
]


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def svg_open(w, h, title):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-label="{esc(title)}">',
        f'<rect width="{w}" height="{h}" rx="10" fill="{BG}"/>',
        '<style>'
        'text{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}'
        '.t{font-size:11px;fill:%s}.h{font-size:14px;font-weight:700;fill:%s}'
        '.k{font-size:10px;fill:%s}.p{font-size:9px;font-weight:700}'
        '</style>' % (TEXT, TEXT, DIM),
    ]


def pad(out, x, y, fill, label=None, label_fill="#000", ox=PAD, oy=PAD):
    px = ox + x * (CELL + GAP)
    py = oy + y * (CELL + GAP)
    out.append(f'<rect x="{px}" y="{py}" width="{CELL}" height="{CELL}" rx="7" fill="{fill}"/>')
    if label:
        out.append(
            f'<text class="p" x="{px + CELL/2}" y="{py + CELL/2 + 3.5}" '
            f'text-anchor="middle" fill="{label_fill}">{esc(label)}</text>'
        )


def axes(out, ox=PAD, oy=PAD):
    for i in range(16):
        out.append(
            f'<text class="k" x="{ox + i*(CELL+GAP) + CELL/2}" y="{oy - 8}" '
            f'text-anchor="middle">{i}</text>'
        )
        out.append(
            f'<text class="k" x="{ox - 8}" y="{oy + i*(CELL+GAP) + CELL/2 + 3.5}" '
            f'text-anchor="end">{i}</text>'
        )


def transport(out):
    """Stop and play are DRAWN, not typed: the geometric glyphs fall back to a
    different font and render as mojibake (the square came out as a-grave)."""
    pad(out, MOD_X, ROW, MODIFIER, "\u00d7", "#fff")
    pad(out, STOP_X, ROW, STOP)
    pad(out, PLAY_X, ROW, PLAY)

    sx = PAD + STOP_X * (CELL + GAP)
    sy = PAD + ROW * (CELL + GAP)
    out.append(f'<rect x="{sx + 11}" y="{sy + 11}" width="12" height="12" rx="2" fill="#fff"/>')

    px = PAD + PLAY_X * (CELL + GAP)
    out.append(
        f'<path d="M{px + 12} {sy + 10} L{px + 24} {sy + 17} L{px + 12} {sy + 24} Z" fill="#04240f"/>'
    )


def grid_size(label_w=LABEL_W):
    w = PAD * 2 + 16 * (CELL + GAP) + label_w
    h = PAD * 2 + 16 * (CELL + GAP) + 46   # room for a two-line caption
    return w, h


def caption(out, w, h, text):
    """Bottom-of-map caption, wrapped to the page.

    A long caption used to run off the right edge and get clipped, silently.
    Wrapping is measured against the actual width rather than guessed, and
    check_captions() fails the build if a line still does not fit."""
    avail = w - PAD * 2
    per_line = max(20, int(avail / 6.6))
    words, lines, cur = text.split(), [], ""
    for word in words:
        trial = (cur + " " + word).strip()
        if len(trial) > per_line and cur:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    if cur:
        lines.append(cur)
    for i, line in enumerate(lines):
        out.append(f'<text class="t" x="{PAD}" y="{h - 26 + i * 15}">{esc(line)}</text>')
    return len(lines)


def note(out, x, y, lines):
    for i, (style, s) in enumerate(lines):
        out.append(f'<text class="{style}" x="{x}" y="{y + i*17}">{esc(s)}</text>')


# --------------------------------------------------------------------------- world
def world():
    w, h = grid_size()
    out = svg_open(w, h, "plinky-life world view")
    axes(out)
    live = {(2, 1), (3, 1), (4, 2), (1, 3), (2, 3), (3, 3), (9, 5), (10, 5), (9, 6),
            (10, 6), (6, 9), (7, 9), (8, 9), (12, 11), (13, 11), (12, 12), (5, 13),
            (6, 14), (4, 14), (5, 15), (0, 7), (1, 7), (2, 8)}
    heads = {3: 0, 7: 1, 11: 2, 14: 3}
    triggered = {(3, 3), (7, 9), (11, 5), (14, 14)}   # the cell each voice took
    for y in range(16):
        for x in range(16):
            if y == ROW and x >= MOD_X:
                continue
            if (x, y) in triggered:
                fill = TRIGGER
            elif x in heads:
                # a playhead sits OVER the world: live cells take the column's
                # colour, brighter for being alive
                v = heads[x]
                fill = V[v] if (x, y) in live else V_DIM[v]
            else:
                fill = CELL_ON if (x, y) in live else CELL_OFF
            pad(out, x, y, fill)
    transport(out)
    lx = PAD + 16 * (CELL + GAP) + 24
    note(out, lx, PAD + 14, [
        ("h", "WORLD"),
        ("t", ""),
        ("t", "Tap any pad to toggle that cell."),
        ("t", ""),
        ("t", "Columns are steps."),
        ("t", "Rows are scale degrees:"),
        ("t", "row 15 is the lowest note,"),
        ("t", "row 0 the highest."),
        ("t", ""),
        ("h", "The four playheads"),
        ("t", "Each voice tints the column"),
        ("t", "it is standing on."),
        ("t", ""),
        ("t", "A live cell inside a column"),
        ("t", "takes that column's colour,"),
        ("t", "brighter for being alive."),
        ("t", ""),
        ("t", "The cell it TOOK lights"),
        ("t", "MAGENTA - the one hue"),
        ("t", "nothing else here uses."),
        ("t", ""),
        ("t", "An empty column is a rest."),
        ("t", ""),
        ("h", "Row 15, right-hand end"),
        ("t", "(13,15)  actions, hold or tap"),
        ("t", "(14,15)  stop"),
        ("t", "(15,15)  play"),
        ("t", ""),
        ("t", "Transport is the same pad in"),
        ("t", "every mode. Never hidden."),
        ("t", ""),
        ("t", "Those 3 cells still live and"),
        ("t", "die with the rest of the"),
        ("t", "world - you just cannot see"),
        ("t", "or paint them."),
    ])
    out.append("</svg>")
    return "\n".join(out)


# -------------------------------------------------------------------------- action
def action():
    w, h = grid_size()
    out = svg_open(w, h, "plinky-life action layer")
    axes(out)
    for y in range(16):
        for x in range(16):
            if y == ROW and x >= MOD_X:
                continue
            if y == 9 and x < 11:
                on = (x == 3)
                pad(out, x, y, "#00909e" if on else ("#33333c" if x == 0 else "#052326"))
            elif y == 10 and x < 11:
                on = (x == 8)                       # the 16-generation pad
                pad(out, x, y, "#00b040" if on else ("#33333c" if x == 0 else "#04220e"))
            elif y == 11 and x < 12:
                on = (x == 8)
                pad(out, x, y, "#c88a00" if on else "#2a1f05")
            elif y == 12 and x < 6:
                names = ["LIFE", "HIGH", "MAZE", "CORL", "34", "SEED"]
                on = (x == 2)
                pad(out, x, y, "#8a1f80" if on else "#2a0a28", names[x],
                    "#fff" if on else "#a060a0")
            elif y == 13 and x < 4:
                pad(out, x, y, V_DIM[x], f"E{x+1}", V[x])
            elif y == 14 and x < 4:
                pad(out, x, y, V[x], f"M{x+1}", "#000")
            elif y == 14 and x < 8:
                pad(out, x, y, V_DIM[x - 4], f"S{x-3}", V[x - 4])
            elif y == 15 and x == 0:
                pad(out, x, y, DANGER, "CLR", "#fff")
            elif y == 15 and x == 1:
                pad(out, x, y, ACTION, "SEE", "#000")
            elif y == 15 and x == 2:
                pad(out, x, y, ACTION, "FRZ", "#000")
            elif y == 15 and x == 3:
                pad(out, x, y, ACTION, "STP", "#000")
            else:
                pad(out, x, y, "#101014")
    transport(out)
    lx = PAD + 16 * (CELL + GAP) + 24
    note(out, lx, PAD + 14, [
        ("h", "ACTIONS - hold or tap (13,15)"),
        ("t", ""),
        ("t", "The world dims underneath so"),
        ("t", "you never lose your place."),
        ("t", ""),
        ("h", "the world"),
        ("t", "row  9  SWING   0-100"),
        ("t", "row 10  LOOP    OFF 1..32 gens"),
        ("t", "row 11  GEN     32nd..8BAR"),
        ("t", "row 12  RULE    LIFE HIGH"),
        ("t", "        MAZE CORL 34 SEED"),
        ("t", ""),
        ("h", "row 13   E1 E2 E3 E4"),
        ("t", "Open that voice's editor."),
        ("t", ""),
        ("h", "row 14   M1..M4   S1..S4"),
        ("t", "M = mute that voice."),
        ("t", "S = solo that voice."),
        ("t", "Lit means you will hear it."),
        ("t", ""),
        ("h", "row 15"),
        ("t", "CLR  wipe the world"),
        ("t", "SEE  sprinkle new cells now"),
        ("t", "FRZ  freeze evolution"),
        ("t", "STP  advance one generation"),
        ("t", ""),
        ("t", "Stays open until you tap x"),
        ("t", "again. E1..E4 take you to the"),
        ("t", "voice editor."),
        ("t", ""),
        ("t", "STP works while stopped."),
    ])
    out.append("</svg>")
    return "\n".join(out)


# --------------------------------------------------------------------------- voice
def voice(printed=False):
    w, h = grid_size(300)
    out = svg_open(w, h, "plinky-life voice editor" + (" (Chords/Drums)" if printed else ""))
    axes(out)
    sel = {1: 1, 3: 4, 5: 7, 7: 0, 9: 4, 11: 5, 13: 6}   # the illustrated voice 2
    rows = {y: (n, name) for y, n, name, _ in PARAM_ROWS}
    for y in range(16):
        for x in range(16):
            if y == ROW and x >= MOD_X:
                continue
            if y not in rows:
                pad(out, x, y, "#0e0e12")
                continue
            n, _ = rows[y]
            if y == 1 and printed:
                pad(out, x, y, "#0e0e12")      # suppressed: the shared selector is row 0
            elif x >= n:
                pad(out, x, y, "#0e0e12")
            elif y == 1:
                pad(out, x, y, V[x] if x == sel[y] else V_DIM[x])
            elif x == sel[y]:
                pad(out, x, y, V[1])
            elif y == 9 and x == 7:
                pad(out, x, y, "#33333c")
            else:
                pad(out, x, y, V_DIM[1])
    if printed:
        for v in range(4):
            pad(out, v, 0, V[v] if v == 1 else V_DIM[v])
    for nx, label, colour in NAV:
        pad(out, nx, SOUND_Y, colour, label, "#fff" if label == "LD" else "#000")
    transport(out)
    lx = PAD + 16 * (CELL + GAP) + 20
    ly = PAD
    out.append(f'<text class="h" x="{lx}" y="{ly + 14}">VOICE EDITOR</text>')
    out.append(f'<text class="t" x="{lx}" y="{ly + 34}">(13,15) then E1..E4</text>')
    for y, n, name, desc in PARAM_ROWS:
        py = PAD + y * (CELL + GAP) + CELL / 2 + 4
        out.append(f'<text class="h" x="{lx}" y="{py - 2}">{esc(name)}</text>')
        out.append(f'<text class="k" x="{lx}" y="{py + 12}">{esc(desc)}</text>')
    caption(out, w, h,
            ("Chords and Drums: the voice pads are row 0, under the printed ALL TREBLE BASS "
             "MELODY, and row 1 is unused. " if printed else
             "Blank faceplates: the voice pads are row 1. On Chords and Drums they move to "
             "row 0 and row 1 goes dark. ")
            + "Selected pad bright, the rest of the row dim. Row 15: LD loads a preset, "
              "SND edits the sound, P2 flips to the behaviour page, PLY plays by hand.")
    out.append("</svg>")
    return "\n".join(out)


# ------------------------------------------------------------------ sound (printed)

# Read off panel_art/chords.png and panel_art/drums.png, which print the same
# synth page. Shortened where a full word will not fit inside a pad.
PRINTED_TOP = ["A", "D", "S", "R", "PAN", "SUB", "HP", "LP",
               "RESO", "DLY", "TIME", "FBK", "VERB", "TAIL", "GLOW", "VOL"]
PRINTED_BOT = ["GLID", "PTCH", "OCT", "CHOR", "FOLD", "STRT", "END", "SPD"]


def sound_printed():
    """The sound page as it lands on the CHORDS and DRUMS overlays, whose pad
    circles run rows 2..13 with printed control rows above and below."""
    w, h = grid_size(300)
    out = svg_open(w, h, "plinky-life sound page on Chords and Drums")
    axes(out)
    TOP = "#2b3f6b"
    BOT = "#1f5147"
    XY = "#3a2b5e"
    BTN = "#5a5570"
    for y in range(16):
        for x in range(16):
            if y == ROW and x >= MOD_X:
                continue
            if y == 0 and x < 4:
                pad(out, x, y, V[1] if x == 1 else V_DIM[x])
            elif 2 <= y <= 6:
                lit = (6 - y) <= (x % 5)
                pad(out, x, y, TOP if lit else "#12151f")
                if y == 2:
                    pad(out, x, y, TOP if lit else "#12151f", PRINTED_TOP[x], "#cfe0ff")
            elif 7 <= y <= 13 and x < 8:
                lit = (13 - y) <= ((x + 2) % 7)
                pad(out, x, y, BOT if lit else "#101a18")
                if y == 7:
                    pad(out, x, y, BOT if lit else "#101a18", PRINTED_BOT[x], "#bfeee0")
            elif 7 <= y <= 13 and x == 8:
                pad(out, x, y, BTN)
            elif 7 <= y <= 13:
                pad(out, x, y, XY)
            elif y == 14 and x == 0:
                pad(out, x, y, ACTION, "<", "#000")
            else:
                pad(out, x, y, "#0e0e12")
    out.append(
        f'<circle cx="{PAD + 12*(CELL+GAP) + CELL/2}" cy="{PAD + 10*(CELL+GAP) + CELL/2}" '
        f'r="9" fill="#d8ccff"/>'
    )
    transport(out)
    lx = PAD + 16 * (CELL + GAP) + 20
    note(out, lx, PAD + 14, [
        ("h", "SOUND on CHORDS"),
        ("h", "and DRUMS"),
        ("t", ""),
        ("t", "Both overlays print the same"),
        ("t", "synth page, and the sliders"),
        ("t", "move onto it - so each pad"),
        ("t", "sits under the label that"),
        ("t", "names what it does."),
        ("t", ""),
        ("h", "rows 2-6"),
        ("t", "A D S R PAN SUB HP LP"),
        ("t", "RESO DELAY TIME FBK"),
        ("t", "VERB TAIL GLOW VOL"),
        ("t", ""),
        ("h", "rows 7-13, x0-7"),
        ("t", "GLIDE PITCH OCT CHORUS"),
        ("t", "FOLD START END SPEED"),
        ("t", ""),
        ("h", "x8, rows 7-13"),
        ("t", "MOD and XY buttons"),
        ("t", ""),
        ("h", "x9-15, rows 7-13"),
        ("t", "the XY pad"),
        ("t", ""),
        ("h", "x0-3, row 0"),
        ("t", "switch voice - under the"),
        ("t", "printed ALL TREBLE BASS"),
        ("t", "MELODY"),
        ("t", ""),
        ("h", "(0,15)-(3,15)  nav strip"),
    ])
    out.append("</svg>")
    return "\n".join(out)


# --------------------------------------------------------------------------- chance
def chance(printed=False):
    """The voice editor's second page: four behaviours read off the world."""
    w, h = grid_size(300)
    out = svg_open(w, h, "plinky-life voice chance page" + (" (Chords/Drums)" if printed else ""))
    axes(out)
    sel = {1: 1, 3: 4, 5: 6, 7: 0, 9: 2, 11: 1}
    rows = {y: n for y, n, _, _ in CHANCE_ROWS}
    for y in range(16):
        for x in range(16):
            if y == ROW and x >= MOD_X:
                continue
            if y not in rows:
                pad(out, x, y, "#0e0e12")
                continue
            n = rows[y]
            if y == 1 and printed:
                pad(out, x, y, "#0e0e12")      # suppressed: the shared selector is row 0
            elif x >= n:
                pad(out, x, y, "#0e0e12")
            elif y == 1:
                pad(out, x, y, V[x] if x == sel[y] else V_DIM[x])
            elif x == sel[y]:
                pad(out, x, y, V[1])
            elif x == 0 and y < 11:
                pad(out, x, y, "#33333c")
            else:
                pad(out, x, y, V_DIM[1])
    if printed:
        for v in range(4):
            pad(out, v, 0, V[v] if v == 1 else V_DIM[v])
    for nx, label, colour in NAV:
        pad(out, nx, SOUND_Y, colour, label, "#fff" if label == "LD" else "#000")
    transport(out)
    lx = PAD + 16 * (CELL + GAP) + 20
    ly = PAD
    out.append(f'<text class="h" x="{lx}" y="{ly + 14}">CHANCE PAGE</text>')
    out.append(f'<text class="t" x="{lx}" y="{ly + 34}">P2 (2,15) flips here</text>')
    for y, n, name, desc in CHANCE_ROWS:
        py = PAD + y * (CELL + GAP) + CELL / 2 + 4
        out.append(f'<text class="h" x="{lx}" y="{py - 2}">{esc(name)}</text>')
        out.append(f'<text class="k" x="{lx}" y="{py + 12}">{esc(desc)}</text>')
    note(out, lx, PAD + 13 * (CELL + GAP) + 6, [
        ("h", "row 15 - both pages"),
        ("t", "LD   load a preset"),
        ("t", "SND  the sound editor"),
        ("t", "SET  these settings"),
        ("t", "PLY  play this voice"),
        ("t", "same on every voice page"),
    ])
    # the readout zone, drawn opposite the finger
    zy = PAD + 0 * (CELL + GAP)
    # the zone is blanked before the text is drawn, so show it blank
    out.append(f'<rect x="{PAD - 2}" y="{PAD - 2}" width="{16*(CELL+GAP) - GAP + 4}" '
               f'height="{4*(CELL+GAP) - GAP + 4}" fill="{BG}"/>')
    zx0, zx1 = PAD - 5, PAD + 16 * (CELL + GAP) - GAP + 5
    zy0, zy1 = zy - 5, zy + 4 * (CELL + GAP) - GAP + 5
    for a, b, c, d in ((zx0, zy0, zx1, zy0), (zx0, zy1, zx1, zy1),
                       (zx0, zy0, zx0, zy1), (zx1, zy0, zx1, zy1)):
        out.append(f'<line x1="{a}" y1="{b}" x2="{c}" y2="{d}" stroke="{V[3]}" '
                   f'stroke-width="1.5"/>')
    out.append(f'<text x="{PAD + 8*(CELL+GAP)}" y="{zy + 2*(CELL+GAP) + 6}" '
               f'text-anchor="middle" fill="{V[3]}" '
               f'style="font-size:26px;font-weight:700;font-family:ui-monospace,monospace">AC 60</text>')
    out.append(f'<text class="k" x="{zx1}" y="{zy1 + 16}" text-anchor="end" fill="{V[3]}">'
               'readout zone - the held value appears here</text>')
    caption(out, w, h,
            ("Chords and Drums: the voice pads are row 0 and row 1 is unused. " if printed else
             "Blank faceplates: the voice pads are row 1. On Chords and Drums they move to "
             "row 0. ")
            + "Left-hand pad of each row is OFF. Hold a pad and the zone furthest from your "
              "hand is blanked and shows the value, tagged.")
    out.append("</svg>")
    return "\n".join(out)


# --------------------------------------------------------------------------- sound
def sound():
    """The stock preset editor, hosted. Layout mirrors the reference panel in
    llm.txt: two slider banks on rows 0-9, the XY pad at x8 y10."""
    w, h = grid_size(300)
    out = svg_open(w, h, "plinky-life hosted synth editor")
    axes(out)
    SLIDER_A = "#2b3f6b"
    SLIDER_B = "#1f5147"
    XY = "#3a2b5e"
    for y in range(16):
        for x in range(16):
            if y == ROW and x >= MOD_X:
                continue
            if y <= 4:
                lit = (4 - y) <= (x % 5)
                pad(out, x, y, SLIDER_A if lit else "#12151f")
            elif y <= 9:
                lit = (9 - y) <= ((x + 2) % 5)
                pad(out, x, y, SLIDER_B if lit else "#101a18")
            elif y <= 14 and x >= 8:
                pad(out, x, y, XY if x < 15 else "#241a3d")
            elif y == 10 and x < 4:
                pad(out, x, y, V[1] if x == 1 else V_DIM[x])
            elif y == 12 and x < 6:
                pad(out, x, y, "#3d3d46")
            elif y == 14 and x == 0:
                pad(out, x, y, ACTION, "<", "#000")
            else:
                pad(out, x, y, "#0e0e12")
    out.append(
        f'<circle cx="{PAD + 11*(CELL+GAP) + CELL/2}" cy="{PAD + 12*(CELL+GAP) + CELL/2}" '
        f'r="9" fill="#d8ccff"/>'
    )
    transport(out)
    lx = PAD + 16 * (CELL + GAP) + 20
    note(out, lx, PAD + 14, [
        ("h", "SOUND on BLOCKS"),
        ("h", "and TOADSTEP"),
        ("t", ""),
        ("t", "The familiar Plinky synth"),
        ("t", "editor, pointed at whichever"),
        ("t", "voice you are editing."),
        ("t", ""),
        ("t", "Voice 1 plays preset 1,"),
        ("t", "and so on across the four."),
        ("t", ""),
        ("h", "rows 0-4, 5-9"),
        ("t", "Two banks of 16 sliders:"),
        ("t", "effects and mix above,"),
        ("t", "the main synth below."),
        ("t", ""),
        ("h", "x8-15, rows 10-14"),
        ("t", "The XY pad, with LFO"),
        ("t", "and env buttons on its right."),
        ("t", ""),
        ("h", "x0-3, row 10"),
        ("t", "Switch voice without leaving."),
        ("t", ""),
        ("h", "x0-5, row 12"),
        ("t", "simple / tune / chop /"),
        ("t", "loop / sync / lowpass gate"),
        ("t", ""),
        ("h", "(0,15)-(3,15)  nav strip"),
        ("t", "x returns to the world."),
    ])
    out.append("</svg>")
    return "\n".join(out)


import os as _os

def check_constants():
    s_all = open(__file__).read()
    """Guard against a repeat of PLY_X being spelled PLAY_X and quietly moving
    the transport pad. Generated maps only stay honest if the generator does."""
    assert (MOD_X, STOP_X, PLAY_X, ROW) == (13, 14, 15, 15), "transport moved"
    navx = [n[0] for n in NAV]
    assert navx == [0, 1, 2, 3], "the nav strip moved"

    # Captions are documentation too, and stale ones survived for months because
    # only their pixel width was ever checked. Assert the coordinates they claim.
    import re as _re
    src = open(_os.path.join(_os.path.dirname(__file__), "..", "src", "panel.cpp")).read()
    rows = _re.search(r"life_param_rows\[\][^=]*=\s*\{(.*?)\};", src, _re.S)
    assert rows, "cannot find life_param_rows to check captions against"
    assert "struct life :" in src, "the panel struct was renamed; the maps may be stale"
    # built at runtime so these needles do not match this check's own text
    back_pad = "(0," + "14)"
    old_sel = "x6" + "-9"
    captions = "".join(t for t in _re.findall(r'\("[ht]",\s*"([^"]*)"\)', s_all))
    assert back_pad not in captions, "a caption still claims a back pad on the sound page"
    assert old_sel not in captions, "a caption still puts the voice selector on the wrong pads"
    assert len(set(navx) | {MOD_X, STOP_X, PLAY_X}) == 7, "a nav pad shares a column"

    # The editor pages differ by faceplate: the panel suppresses its own VOICE row
    # on a printed plate and puts the shared selector on row 0 instead
    # (param_row_for_y: "if (i == 0 && plate_is_printed()) return -1"). Both
    # variants must exist, or one faceplate reads a map of the other.
    assert "if (i == 0 && plate_is_printed()) return -1;" in src, \
        "the printed-plate voice row rule changed; the _printed maps may be wrong"
    assert PARAM_ROWS[0][0] == 1 and CHANCE_ROWS[0][0] == 1, \
        "the editor VOICE row moved off row 1"

    # The manual lists the settings pages by name; keep the count honest.
    pages = _re.search(r"settings_page_count\(void\) \{ return (\d+); \}", src)
    assert pages, "cannot find settings_page_count"
    man = open(_os.path.join(_os.path.dirname(__file__), "manual.md")).read()
    listed = sum(man.count("`" + n + "`") > 0 for n in
                 ("KEY ", "SCAL", "OCT ", "GEN ", "RULE", "FLOR", "SEED", "STAB",
                  "SWNG", "SWPT", "OUT ", "PORT", "CC  ", "CIN ", "COUT", "CV  ", "NIN "))
    assert listed == int(pages.group(1)), \
        f"manual lists {listed} settings pages, the panel has {pages.group(1)}"


def check_captions():
    """No caption may run off the edge of its own map."""
    import re
    for name in ("world", "action", "voice", "voice_printed", "chance",
                 "chance_printed", "sound", "sound_printed"):
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "img", name + ".svg")
        svg = open(path).read()
        width = int(re.search(r'width="(\d+)"', svg).group(1))
        for m in re.finditer(r'<text class="t" x="(\d+)"[^>]*>([^<]+)</text>', svg):
            need = int(m.group(1)) + len(m.group(2)) * 6.6
            assert need <= width, f"{name}.svg: caption overflows by {need - width:.0f}px"


def main():
    check_constants()
    here = os.path.dirname(os.path.abspath(__file__))
    outdir = os.path.join(here, "img")
    os.makedirs(outdir, exist_ok=True)
    for name, fn in (("world", world), ("action", action),
                     ("voice", voice), ("voice_printed", lambda: voice(True)),
                     ("chance", chance), ("chance_printed", lambda: chance(True)),
                     ("sound", sound), ("sound_printed", sound_printed)):
        path = os.path.join(outdir, name + ".svg")
        with open(path, "w") as f:
            f.write(fn())
        print("wrote", os.path.relpath(path, os.path.dirname(here)))
    check_captions()


if __name__ == "__main__":
    main()
