# MacinTalk Voices — NVDA add-on, source

An NVDA synthesizer add-on that speaks with the original Macintosh speech code
of 1984 to 1996: MacinTalk 1, MacinTalk 2, MacinTalk 3, MacinTalk Pro, and
MacinTalk Pro in Mexican Spanish, run under a 68000 emulator inside NVDA.
Thirty-six voices, with every engine and every voice file inside the add-on.

Version 0.2. Author: Muhammed Musthafa R V Edappal —
https://github.com/muhammedmusthafarvedappal

## A separate project

This is a separate project. Tamas Geczy does not make it, test it or support
it. Problems with it should be reported to the add-on's author, Muhammed
Musthafa R V Edappal, and not to him. It is not the outSPOKEN add-on from
http://github.com/tgeczy/outspoken-speech.

## What is in here

This archive is **code and build scripts only**. It carries no engine and no
voice data — those go in the `.nvda-addon` and nowhere else. See "Filling in
the engine data" below before you build.

```
addon/                          the add-on source, as it is packaged
  manifest.ini
  NOTICE.md                     credits and licence, read this
  LICENSE.txt                   MIT, for the code
  doc/en/readme.html            the add-on's help page
  synthDrivers/
    macintalkvoices.py          the NVDA synthesizer driver
    _macintalkvoices/
      osp.py                    ctypes binding to the emulator host
      engine.py                 MacinTalk 1: the .sp driver protocol
      macintalk2.py             MacinTalk 2: the Component Manager protocol
      macintalk3.py             MacinTalk 3: the same, nineteen voices
      macintalkpro.py           MacinTalk Pro, English and Spanish
      ospaudio.py               audio the Pro engines hand over as they render
      nrl.py, numwords.py       letter-to-sound rules, number reading
                                (numwords counts in Spanish as well)
      voices.py                 reads a voice's ttvd (Apple's VoiceDescription)
      rom.py                    finds the engines
tools/
  render.py                     the verification harness
  stubs/                        stand-ins for NVDA's modules, so the driver can
                                run outside NVDA
build_addon.py                  builds the .nvda-addon from addon/
```

## The engines, and what each one needs

```
rom/macintalk1/          MacinTalk 1 (1984), two voices: male, female
    DRVR_1030.bin  TALK_1001.bin  RULZ_1129.bin  DICT_-4048.bin
rom/macintalk2/          MacinTalk 2 (1992), ten voices
    Cecy_1.bin  Cecy_3.bin  thng_1.bin  thng_3.bin  ttop_1.bin  ttph_1.bin
    ttsd_1.bin  ttsd_2.bin  ttsr_1.bin  ttss_0.bin  resources.tsv
rom/macintalk3/          MacinTalk 3, nineteen voices
    ttvi_3..ttvi_10.bin  ttsp_1.bin  ttss_0.bin  thng_1.bin  resources.tsv
rom/macintalkpro/        MacinTalk Pro (1993), Agnes, Bruce, Victoria
    gtse_*.bin  gtsm_*.bin  gtsa_*.bin  gtsp_*.bin  gtst_*.bin
    gtsg_*.bin  gtsi_128.bin  thng_128.bin  rsrcfork.bin  datafork.bin
    resources.tsv
rom/macintalkespanol/    MacinTalk Pro in Mexican Spanish (1996), Carlos,
                         Catalina -- a different engine, and no data fork:
                         its front end is rule tables rather than a lexicon
    gtse_99.bin  gtsm_*.bin  gtst_*.bin  gtsp_2.bin  ttss_9.bin
    rsrcfork.bin  resources.tsv
rom/voices/<name>/       one folder per voice. MacinTalk 2 and 3 voices are a
                         ttvd and (for some MacinTalk 3 voices) a ttvw;
                         MacinTalk Pro voices are a ttvd, a gtsv, and a gtss
                         read out of the voice file's own rsrcfork.bin
```

`resources.tsv` is not Apple's; it is the extractor's index of resource type,
id, resource-map offset and Mac resource name. **MacinTalk Pro looks its
modules up by name**, not by id, so an extraction without the index is an
engine that cannot start.

## Filling in the engine data

This archive is code only. The published `.nvda-addon` carries the engines and
every voice inside its `rom/` folder, so the data has to be in place before
`build_addon.py` will produce a bundle that speaks:

```
rom/macintalk1  rom/macintalk2  rom/macintalk3  rom/macintalkpro
rom/macintalkespanol  rom/voices/<name>/...
addon/synthDrivers/_macintalkvoices/osp_host.dll       the 64-bit host
addon/synthDrivers/_macintalkvoices/osp_host_x86.dll   the 32-bit host
```

The two host DLLs are the 64-bit and 32-bit Windows builds that ship with the
add-on. An older 32-bit-only host cannot run MacinTalk 3 or MacinTalk Pro: they
need a 68020/68040, resource lookup by name, and a File Manager that answers
completion routines. `tools/` and `build_addon.py` do not need them.

## Building the add-on

```
python3 build_addon.py            # writes dist/MacinTalk-Voices-0.2.nvda-addon
```

The add-on is a zip of the *contents* of `addon/`, with `manifest.ini` at the
root. That is all NVDA requires. `build_addon.py` refuses to build a bundle
NVDA would refuse to install: every manifest key NVDA requires must parse as a
plain string, and an unquoted comma makes configobj read the value as a list.
That is exactly how 0.1 failed to install on 2026-12-30.

## Changes made for this add-on

* The engines and the voice data ship inside the add-on, in `rom/`. Muhammed
  asked for this specifically: install it and it speaks, nothing to extract.
* `rom.py` searches the add-on's `rom` folder first, then
  `%APPDATA%\nvda\macintalkvoices-roms`, then the older
  `%APPDATA%\nvda\outspoken-roms` that 0.1 read (so a user can still drop in a
  different extraction, without being able to break the bundled one).
* `outspokenRom.py` from the reference driver — the first-run dialog that
  asked the user to supply the engine — is not shipped. There is nothing left
  to ask for.
* Rebranded: manifest name, summary, description, author and url; a help page
  and a notice.
* **0.2** adds MacinTalk 3, MacinTalk Pro and MacinTalk Pro in Spanish to the
  twelve voices of 0.1. The driver grew a voice list that walks every engine
  present, a rebuild when the user changes MacinTalk Pro voice (that engine
  holds one voice at a time), in-place voice switching for MacinTalk 3, and a
  pitch offset for the component engines. `voices.py` learned the Pro and
  Spanish engines and stopped taking `resources.tsv` for a resource — that
  alone cost every MacinTalk 2 voice when the folder arrived from the classic
  resource set rather than from Josh's installer.
* **Every voice id in 0.1 is unchanged** (`male`, `female`, `mtk2:Ben` ...).
  NVDA persists the voice id, so a renamed id silently resets a user's choice.
  The new ids follow the same scheme: `mtk3:Fred`, `gala:Bruce`, `cami:Carlos`.
  The synthesizer's *name* did change, and NVDA keeps a synthesizer's settings
  under its name: anyone upgrading from 0.1 picks "MacinTalk voices" in NVDA's
  speech settings once and sets voice, rate and pitch again. Their old values
  are still in the config under `outspoken`, which is the other add-on's
  section, so they are deliberately not read.
* **0.2 gives the add-on an identity of its own**, so that it can be installed
  next to the outSPOKEN add-on and each keeps its own settings: the driver
  module (`macintalkvoices.py`), the engine package (`_macintalkvoices`), the
  synthesizer name (`macintalkvoices`) and the manifest name (`MacinTalk
  Voices`) are all this project's own. The engine package is imported by
  package name, not as loose modules on `sys.path`: two flat modules called
  `rom`, `osp` or `voices` in one NVDA process would answer for both add-ons,
  whichever loaded first. The readme, the help page and NOTICE.md now say that
  this is a separate project which Tamas Geczy does not make, test or support.
* Nothing in the MacinTalk 1 or MacinTalk 2 engine protocol, the emulator
  bindings or the 0.1 audio path was changed. The twelve 0.1 voices render
  byte-for-byte the audio they rendered in 0.1, which is checked below.

## Verifying that the engines really speak

`tools/render.py` imports the add-on's real driver, with `tools/stubs/` standing
in for NVDA's own modules, drives it exactly as NVDA would (`_set_voice`,
`_set_rate`, `_set_pitch`, `speak`), captures what the driver hands to the
sound player, and writes a WAV per utterance. It also fails loudly, rather than
quietly, on a voice that renders nothing: a voice that appears in the list and
says nothing is worse than one that is absent.

On Windows it needs a Windows Python, because the emulator is a Windows DLL.
On Linux, build the same C source as a shared library and point the harness at
it:

```
ADDON_DIR=/path/to/addon OSP_HOST_LIB=/path/to/libosp_host.so \
    python3 tools/render.py
```

It is the same source as the DLL, which is why measuring through it says what
the DLL does.

Measured on this build (0.2, GCC 11.4, the Linux host build of outspoken-nvda
2.1.0, rate 50, pitch 50):

* 36 voices offered, 36 of 36 rendered audio. Every voice gets a phrase; the
  Spanish ones get Spanish.
* The twelve 0.1 voices render **byte-for-byte identical audio to 0.1**
  (SHA-1 of the 16-bit PCM matches for all twelve).
* Carlos: "Hola, buenos días. Tengo 25 años y hablo español." 5.15 s, peak
  −0.9 dBFS, RMS −14.9 dBFS. Catalina: the same sentence, 5.20 s, peak
  −2.3 dBFS, RMS −17.2 dBFS.
* MacinTalk 3 and Pro voices: 1.65 s to 5.24 s for the same sentence, peak
  −4.9 to 0.0 dBFS, no clipping except Deranged and Hysterical, which reach
  0.0 dBFS and clip a handful of samples out of a hundred thousand.
* Rate 0 to 100 on MacinTalk 2 (Ben): 7.66 s down to 1.10 s for the same
  sentence. On Carlos: 13.92 s down to 3.65 s.
* Pitch 0/50/100, measured fundamental: MacinTalk 3 Fred 60/115/229 Hz, Pro
  Agnes 122/247/405 Hz, Carlos 64/110/208 Hz. MacinTalk 2's pitch setting is
  inert by measurement and deliberately left alone (see macintalk2.Engine).
* Crossing between engines in one session, both directions, including the
  MacinTalk Pro rebuild: 12 of 12 switches rendered audio.
* Rendering a phrase takes 60 to 280 ms of CPU, depending on the engine.

That verifies the engines, the voice data, the driver glue and the audio path.
It does not run NVDA itself, and it does not exercise the 32-bit DLL.
