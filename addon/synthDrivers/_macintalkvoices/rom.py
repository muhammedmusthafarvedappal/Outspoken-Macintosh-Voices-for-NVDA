# -*- coding: utf-8 -*-
"""Find the MacinTalk engine files.

**The engine ships inside this add-on**, in the `rom` folder at the top of the
add-on, because that is what Muhammed asked for: install it and it speaks, with
nothing to extract and no folder to fill in. The layout is:

    rom/
        macintalk1/          DRVR_1030.bin, TALK_1001.bin, RULZ_1129.bin,
                             DICT_-4048.bin        -- MacinTalk 1 (1984)
        macintalk2/          Cecy_1, Cecy_3, thng_*, ttop_1, ttph_1, ttsd_*,
                             ttsr_1, ttss_0        -- MacinTalk 2
        macintalk3/          ttvi_3..ttvi_10, ttsp_1, ttss_0, thng_1
                                                   -- MacinTalk 3
        macintalkpro/        gtse_*, gtsm_*, gtsa_*, gtsp_*, gtst_*, rsrcfork.bin,
                             datafork.bin          -- MacinTalk Pro (English)
        macintalkespanol/    gtse_99, gtsm_*, gtst_*, rsrcfork.bin
                                                   -- MacinTalk Pro, Spanish
        voices/<name>/       a voice each: ttvd_* (MacinTalk 2 and 3), or
                             ttvd_* + gtsv_* + gtss_* + rsrcfork.bin (Pro)

The folder is searched recursively, so a flat copy works as well as this tree.

A user's own folder still works and is searched *second*:
`macintalkvoices-roms` in NVDA's configuration folder, and, for anyone who set
it up for 0.1, the older `outspoken-roms` folder after that. Either is a way to
drop in a different extraction -- but the bundled copy wins, so an incomplete
or stale folder cannot break a working install.

Note that a file kept *inside* the add-on folder is replaced on every
add-on upgrade; the bundled copy is meant to be managed by the add-on,
not edited.
"""
import os

FILES = {
    "DRVR_1030.bin": "the 1984 MacinTalk engine, named '.sp'",
    "TALK_1001.bin": "MacinTalk Rules",
    "RULZ_1129.bin": "letter-to-sound rules (needed for English text)",
    "DICT_-4048.bin": "Berkeley's exception dictionary (optional)",
}

#: `RULZ` only drives the English front end. Without it the synthesiser still
#: speaks, but only if it is handed phonemes, which no screen reader does.
REQUIRED = ("DRVR_1030.bin", "TALK_1001.bin")


def _config_base():
    try:
        import globalVars
        return globalVars.appArgs.configPath
    except Exception:
        return os.path.join(os.path.expanduser("~"), ".nvda")


def config_dir():
    """`<nvda user config>/macintalkvoices-roms` -- an extra, optional root."""
    return os.path.join(_config_base(), "macintalkvoices-roms")


def legacy_config_dir():
    """`<nvda user config>/outspoken-roms` -- where 0.1 kept its extra ROMs.

    Read, never written, and only as a fallback: this add-on's own folder name
    is its own, so a friend who set that folder up for 0.1 is not left with a
    synthesizer that has stopped finding it.
    """
    return os.path.join(_config_base(), "outspoken-roms")


def addon_dir():
    """The root of this add-on, where the bundled `rom` folder lives."""
    here = os.path.dirname(os.path.abspath(__file__))   # .../synthDrivers/_macintalkvoices
    return os.path.dirname(os.path.dirname(here))         # .../addon


def search_roots():
    """Bundled engine first, then the user's own folders if they have one."""
    return [os.path.join(addon_dir(), "rom"), config_dir(),
            legacy_config_dir()]


def find():
    """-> ({name: path}, [missing names]).

    Searches each root recursively, so the layout the bundled copy uses
    (`rom/macintalk1/DRVR_1030.bin`) works as well as a flat folder.
    """
    found = {}
    for root in search_roots():
        if not os.path.isdir(root):
            continue
        for dirpath, _dirs, names in os.walk(root):
            for n in names:
                if n in FILES and n not in found:
                    found[n] = os.path.join(dirpath, n)
    return found, [n for n in FILES if n not in found]


#: The dictionary only improves pronunciation; the engine speaks without it.
OPTIONAL = ("DICT_-4048.bin",)

#: Every engine, the folder it lives in, and the file that proves it is there.
#: Reported by `describe` and used by nothing else: each engine module decides
#: for itself whether it can speak, because the answer is a set of files and
#: not one file. Kept here so that a user reading the log sees one list of
#: everything that was looked for rather than one list per engine.
ENGINES = (
    ("MacinTalk 1", "macintalk1", "DRVR_1030.bin"),
    ("MacinTalk 2", "macintalk2", "Cecy_1.bin"),
    ("MacinTalk 3", "macintalk3", "ttvi_10.bin"),
    ("MacinTalk Pro", "macintalkpro", "gtse_1.bin"),
    ("MacinTalk Pro (Spanish)", "macintalkespanol", "gtse_99.bin"),
)


def usable():
    """True when there is enough to speak English."""
    found, _ = find()
    return all(n in found for n in REQUIRED) and "RULZ_1129.bin" in found


def describe():
    """One line per engine, plus the 1984 driver's own files."""
    found, missing = find()
    roots = search_roots()
    lines = ["Engine folders: %s" % ", ".join(roots)]
    for label, folder, marker in ENGINES:
        where = None
        for root in roots:
            p = os.path.join(root, folder)
            if os.path.isfile(os.path.join(p, marker)):
                where = p
                break
        lines.append("  %-26s %s"
                     % (label, where or "MISSING (%s)" % marker))
    for n, what in FILES.items():
        lines.append("  %-26s %s   (%s)"
                     % (n, "found" if n in found else "MISSING", what))
    return "\n".join(lines)
