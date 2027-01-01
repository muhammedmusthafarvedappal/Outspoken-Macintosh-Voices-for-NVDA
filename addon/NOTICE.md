# Notices and credits

**MacinTalk Voices**, an NVDA synthesizer add-on.

Add-on by Muhammed Musthafa R V Edappal — https://github.com/muhammedmusthafarvedappal

## A separate project

This is a separate project. **Tamas Geczy does not make it, test it or support
it.** Problems with it should be reported to the add-on's author, Muhammed
Musthafa R V Edappal, and not to him. It is **not** the outSPOKEN add-on from
http://github.com/tgeczy/outspoken-speech.

Nothing here is claimed as original work of the add-on's author. What follows
says who made each part and under what terms it is included.

## The engine and the voice data

The engine code and the voice files in `rom/` are the original 68000 Macintosh
speech software and voice data from 1984 to 1996. MacinTalk 1 and MacinTalk 2
were taken, unmodified, from the release installer of **Josh Kennedy's
outSPOKEN Voices SAPI5 project**.

MacinTalk 3, MacinTalk Pro (English) and MacinTalk Pro in Mexican Spanish, with
their voices, were taken unmodified from the classic Macintosh speech resources
supplied for this release: the `macintalk3`, `macintalkpro` and
`macintalkespanol` folders and the matching voice folders. The Spanish engine
and its two voices are the MacinTalk Pro build Apple gave away free of charge
in 1996 as part of PlainTalk 1.5; nothing here is a reimplementation of them.

Those projects' own notices state that the engine and the voice data are the
work of their owners and are **not** covered by their MIT licences. The same is
true here. The relevant rights holders are, as far as the record goes:

* **Apple Inc.** — MacinTalk, the Macintosh's built-in speech synthesizer, and
  the MacinTalk 1, 2, 3 and Pro engines and voices, English and Spanish.
* **Berkeley Systems, Inc.** — outSPOKEN, the first screen reader for a
  graphical user interface, which spoke through MacinTalk.
* **ALVA Access Group** — outSPOKEN's later publisher.

This add-on redistributes that material as it was published in the project
above, with no modification, for use with a screen reader on Windows. No
ownership is claimed and no licence is granted over it. If you hold rights in
this material and object to its inclusion, it can be removed from a later
build.

## The 68000 emulator

`osp_host.dll` and `osp_host_x86.dll` run the engine code above under the
**Musashi** 68000 CPU emulator. They are the 64-bit and 32-bit Windows builds
of the host published with version 2.1.0 of **Tamas Geczy's outspoken-nvda**,
MIT, which is the build that can
run MacinTalk 3 and MacinTalk Pro as well as the two older engines. Musashi is
MIT, Copyright (c) 1998-2026 Karl Stenerud. The Macintosh engine code the host
executes is not covered by that licence and is included under the terms in the
section above.

## The driver

The Python driver in `synthDrivers/` is built on the reference driver published
in Josh Kennedy's project (`bin/outspoken.py`, `bin/_outspoken/`), which he
describes as earlier versions of files from **Tamas Geczy's outspoken-nvda**,
published under the MIT licence:

```
MIT License

Copyright (c) 2026 Tamas Geczy

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

Josh Kennedy's own code in that project is MIT, Copyright (c) 2026 Josh
Kennedy. The MacinTalk 3 and MacinTalk Pro engine modules
(`macintalk3.py`, `macintalkpro.py`), `voices.py`, `numwords.py`, `ospaudio.py`
and the updated `osp.py` binding are Tamas Geczy's, from the same MIT project.
Changes made for this add-on — shipping the engines and voice data inside the
add-on, finding them from the add-on's own folder, rebranding, adding the
Spanish and Pro voices to the voice list, and removing the first-run "you must
supply the engine" dialog — are released under the same MIT licence.

## What this add-on changed

* The engines and the voice data ship inside the add-on (`rom/`), so nothing
  has to be extracted or supplied by the user. This was Muhammed's decision and
  is the reason this add-on exists rather than using an existing one.
* Version 0.2 adds MacinTalk 3, MacinTalk Pro and MacinTalk Pro in Spanish
  alongside the twelve voices of 0.1. Every voice id in 0.1 is unchanged, and
  the audio of those twelve is byte-for-byte what 0.1 rendered.
* `synthDrivers/_macintalkvoices/rom.py` looks in the add-on's `rom` folder
  first, then in `%APPDATA%\nvda\macintalkvoices-roms`, then in the older
  `%APPDATA%\nvda\outspoken-roms` that 0.1 read.
* `outspokenRom.py` from the reference driver (a first-run dialog asking for engine files)
  is gone: there is nothing left to ask for.
* **0.2** gives the add-on an identity of its own, so that it can be
  installed alongside the outSPOKEN add-on and each keeps its own settings:
  the driver module, the engine package, the synthesizer name and the add-on's
  manifest name are all this project's own. The engine package is imported as
  a package of its own (`_macintalkvoices`) rather than as loose modules on
  `sys.path`, because two flat modules called `rom` or `osp` in one NVDA
  process would answer for both add-ons.
* Manifest, help page and this notice.
