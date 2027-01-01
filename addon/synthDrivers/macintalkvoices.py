# -*- coding: utf-8 -*-
"""NVDA synthesizer driver for the MacinTalk voices (1984-1996).

The engine is the real 68000 Macintosh speech code, run under the Musashi
emulator inside NVDA's own process. No bridge is needed: the emulator host
DLL is native for both architectures, so unlike a 32-bit engine this never
touches SynthDriverProxy32.

**The engines and the voice data ship with the add-on**, in its `rom` folder:
MacinTalk 1 (1984, two voices), MacinTalk 2 (ten), MacinTalk 3 (nineteen),
MacinTalk Pro (Agnes, Bruce, Victoria) and MacinTalk Pro in Mexican Spanish
(Carlos, Catalina). See `_macintalkvoices/rom.py` for the layout. Nothing has to be
extracted or supplied.

**Three rules this file exists to obey.** Each was learned by breaking it:

1. *Never block the render loop on playback.* `WavePlayer.feed()` blocks until
   the device has room, for as long as the audio lasts. With that in the render
   loop, `synthDoneSpeaking` could not be reported until an utterance had
   finished being pushed -- and NVDA paces what it sends on that notification,
   so every keystroke arrived a letter late. Feeding has its own thread.
2. *Hand the player a whole utterance at a time.* Slicing created a holding
   area where rendered audio waited to be discarded: 367 of 435 utterances were
   thrown away before reaching the device in one session, heard as words cut in
   half and as silence lasting a dozen keystrokes.
3. *Discard work by draining, never by stamping it.* A generation counter
   compared at render time froze the driver silent -- 615 utterances spoken,
   then 194 consecutive items discarded unheard, with no recovery. Permanently
   silent is a far worse failure than occasionally speaking something stale.
4. *Only the worker touches the emulator.* There is one 68000 and it has no
   lock. Anything that drives it -- a component call, opening an engine,
   closing one -- happens on the worker thread and nowhere else. NVDA calls
   `_set_voice`, `_set_rate` and `terminate` on its main thread while the
   worker may be inside `speak()`, and two threads stepping one CPU corrupts
   it: buzzing that survives every later utterance (issue #1), and for
   `close()` a DLL unloaded out from under running code.

   Settings therefore *record what the user asked for* and the worker
   *reconciles* before each utterance. Not events on the speech queue --
   `cancel()` drains that queue, and NVDA cancels between changing a setting
   and speaking the confirmation of it, so a queued voice change would be
   eaten and the confirmation spoken in the old voice. Comparing state
   converges even when an individual change is missed.

The shape that satisfies the first three is the shape the Amiga Narrator
add-on already had: a queue, a worker, one feed call per utterance, and a
cancel that empties the queues and stops the player.
"""
import os
import queue
import sys
import threading
import time

import nvwave
import speech.commands
from logHandler import log
from autoSettingsUtils.driverSetting import BooleanDriverSetting, NumericDriverSetting
from synthDriverHandler import (SynthDriver, VoiceInfo, synthDoneSpeaking,
                                synthIndexReached)

_HERE = os.path.dirname(os.path.abspath(__file__))
_ENGINE_DIR = os.path.join(_HERE, "_macintalkvoices")
# The engine modules are a package of their own, imported by package name,
# rather than loose modules beside the driver on `sys.path`. Both reasons were
# learned the hard way. This add-on can be installed next to the outSPOKEN
# add-on it descends from, and two flat modules called `rom`, `osp` or `voices`
# in one NVDA process collide in `sys.modules`: whichever loaded first would
# answer for both add-ons. And a package whose name belongs to this add-on
# cannot be shadowed by a module of somebody else's.
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from _macintalkvoices import rom                              # noqa: E402

#: The rate the driver writes into its own SoundHeader, rounded. The error is
#: 0.002%. Declaring a "nicer" 22050 without resampling would run the voice
#: 0.93% flat, and resampling properly would cost a per-sample Python loop on
#: every utterance. WASAPI resamples in shared mode anyway.
OUT_RATE = 22254

#: Only the two table-0 voices are offered. `$3A` selects a second formant
#: table (docs/driver-api.md); the result is thin and chipmunk-like rather than
#: the Amiga narrator's documented robotic mode, which has not been found.
_VOICES = [("male", "Male", 110), ("female", "Female", 250)]


def _catalogue():
    """Every voice the user can actually run, across every engine present.

    Built, never hardcoded. The add-on ships both engines, but a file can go
    missing and a user may add a folder of their own, so a fixed list could
    offer voices that cannot speak -- and a synthesizer that lists a voice and
    then says nothing is worse than one that does not list it.

    -> [(id, label, kind, payload)] where `kind` picks the engine module and
    `payload` is whatever that module needs: a base pitch for `.sp`, a Voice
    record for MacinTalk 2.
    """
    out = []
    found, _missing = rom.find()
    if all(n in found for n in rom.REQUIRED) and "RULZ_1129.bin" in found:
        # `male` and `female`, unprefixed, because NVDA persists the voice id
        # and these two shipped first. Renaming them to `sp:male` would silently
        # reset the voice of every existing user on upgrade. Labels are free to
        # change; ids are not.
        for vid, label, hz in _VOICES:
            out.append((vid, "%s (MacinTalk 1)" % label, "sp", hz))
    try:
        from _macintalkvoices import macintalk2
        if macintalk2.usable(rom.search_roots()):
            files, mt2 = macintalk2.find(rom.search_roots())
            for v in mt2:
                out.append(("mtk2:" + v.name, "%s (MacinTalk 2)" % v.name,
                            "mtk2", v))
    except Exception:
        log.debug("MacinTalk voices: MacinTalk 2 unavailable", exc_info=True)
    try:
        from _macintalkvoices import macintalk3
        if macintalk3.usable(rom.search_roots()):
            folder, mt3 = macintalk3.find(rom.search_roots())
            for v in mt3:
                out.append(("mtk3:" + v.name, "%s (MacinTalk 3)" % v.name,
                            "mtk3", v))
    except Exception:
        log.debug("MacinTalk voices: MacinTalk 3 unavailable", exc_info=True)
    try:
        from _macintalkvoices import macintalkpro
        if macintalkpro.usable(rom.search_roots()):
            folder, pro = macintalkpro.find(rom.search_roots())
            for v in pro:
                # The creator prefixes the id -- `gala:Bruce`, `cami:Carlos` --
                # because English Pro and Spanish Pro are two synthesisers with
                # one engine between them, and a name alone would collide if a
                # future extraction ever shipped a voice in both.
                out.append(("%s:%s" % (v.creator, v.name),
                            "%s (MacinTalk Pro)" % v.name, "gala", v))
    except Exception:
        log.debug("MacinTalk voices: MacinTalk Pro unavailable", exc_info=True)
    return out


#: Which of the engine kinds takes a voice record rather than a base pitch.
_COMPONENT_KINDS = ("mtk2", "mtk3", "gala")


def _language(kind, payload):
    """The voice's own language tag, for NVDA's automatic language switching.

    Only the Spanish Pro (`cami`) voices are not English; MacinTalk 1, 2 and 3
    and English Pro are all US English, and saying so is what lets NVDA reach
    for them when it meets Spanish or English text rather than leaving the
    synthesizer's own language to decide.
    """
    if kind in _COMPONENT_KINDS and getattr(payload, "creator", "") == "cami":
        return "es"
    return "en"


#: The engine is useful from about 60 to 900 -- a letter takes 0.30 s at 150,
#: 0.18 s at 250, 0.07 s at 400. Geometric, so the midpoint is a comfortable
#: 232 instead of spending most of the slider in the slow half.
_RATE_MIN, _RATE_MAX = 60.0, 900.0


class SynthDriver(SynthDriver):
    name = "macintalkvoices"
    description = "MacinTalk voices (1984-1996)"

    # Every numeric setting is declared by hand with
    # ``availableInSettingsRing=True``. ``SynthDriver.RateSetting()`` and
    # friends do not reliably carry that flag on NVDA 2024.1 and later; a
    # numeric setting without it empties the settings ring, and an empty ring
    # means NVDA loads no synthesizer at all. This is what broke four builds
    # on 2026.3.3.
    supportedSettings = (
        SynthDriver.VoiceSetting(),
        NumericDriverSetting(
            "rate", _("&Rate"), defaultVal=50, minVal=0, maxVal=100, minStep=1,
            availableInSettingsRing=True,
        ),
        NumericDriverSetting(
            "pitch", _("&Pitch"), defaultVal=50, minVal=0, maxVal=100, minStep=1,
            availableInSettingsRing=True,
        ),
        # The 1984 rules cannot count: `RULZ` bucket 26 holds the ten digit
        # names and nothing else, so `30` is spoken "three zero". Reading them
        # as words is an addition on our side, and it is offered rather than
        # imposed -- digit by digit is genuinely easier to follow for phone
        # numbers, version strings and long identifiers, and some users want the
        # engine exactly as it was.
        BooleanDriverSetting(
            "numberWords",
            _("Read &numbers as words (thirty, not three zero)"),
            defaultVal=True,
            availableInSettingsRing=True,
        ),
    )
    supportedCommands = {speech.commands.IndexCommand}
    supportedNotifications = {synthIndexReached, synthDoneSpeaking}

    @classmethod
    def check(cls):
        """Only offer the synthesizer when it can actually speak.

        One that appears in the list and then says nothing is worse than one
        that is absent. The engine ships with the add-on, so this failing
        means a damaged or partial install.
        """
        try:
            import ctypes
            from _macintalkvoices import osp
            # Importing `osp` only works out a path; the DLL is what actually
            # has to load, and it is the half that can be wrong.
            #
            # A 32-bit NVDA loading a 64-bit build raises
            # "[WinError 193] %1 is not a valid Win32 application", and until
            # this check existed that happened *after* the user had selected
            # the synthesizer: it appeared in the list, took the selection, and
            # then never spoke. Reported as "it loads but there is no speech",
            # which is a much harder thing to diagnose than not being offered.
            ctypes.CDLL(osp.DLL)
        except Exception:
            log.debug("MacinTalk voices: the emulator will not load", exc_info=True)
            return False
        # Either engine is enough. Requiring `.sp` would hide MacinTalk 2 from
        # a user who extracted only that, which their disk image decides, not
        # us.
        return bool(_catalogue())

    def __init__(self):
        super().__init__()
        self._rate, self._pitch = 50, 50
        self._numberWords = True
        self._engineRate = 0
        self._voiceCatalogue = None
        self._voiceId = None
        cat = self._catalogue()
        if cat:
            self._voiceId = cat[0][0]
        self._engine = None
        self._engineKind = None
        self._engineError = None
        self._voiceRefused = None
        self._stopped = False
        self._audioOut = False           # is there audio worth interrupting?
        self._nSpoken = self._nEmpty = 0
        self._lastReport = 0.0
        self._queue = queue.Queue()
        self._audioQueue = queue.Queue()
        self._player = self._makePlayer()
        self._feeder = threading.Thread(target=self._feed,
                                        name="macintalkvoices-feed", daemon=True)
        self._feeder.start()
        self._worker = threading.Thread(target=self._run, name="macintalkvoices",
                                        daemon=True)
        self._worker.start()

    # -- audio -------------------------------------------------------------
    def _makePlayer(self):
        """Build a WavePlayer across NVDA config generations.

        2025.1 removed config.conf["speech"]["outputDevice"] in favour of
        config.conf["audio"]["outputDevice"]. Each attempt has to be a
        callable: building the argument dicts up front would evaluate every
        config lookup before the first try block could catch anything.
        """
        import config
        base = dict(channels=1, samplesPerSec=OUT_RATE, bitsPerSample=16)
        try:
            from nvwave import AudioPurpose
            purpose = {"purpose": AudioPurpose.SPEECH}
        except Exception:
            purpose = {}

        def modern():
            return nvwave.WavePlayer(
                outputDevice=config.conf["audio"]["outputDevice"],
                **base, **purpose)

        def legacy():
            return nvwave.WavePlayer(
                outputDevice=config.conf["speech"]["outputDevice"], **base)

        def default():
            return nvwave.WavePlayer(**base, **purpose)

        def bare():
            return nvwave.WavePlayer(1, OUT_RATE, 16)

        last = None
        for attempt in (modern, legacy, default, bare):
            try:
                return attempt()
            except Exception as e:
                last = e
        raise last

    #: 8-bit unsigned to 16-bit signed is "subtract 128, scale by 256", which
    #: in little-endian means a zero low byte and the sample with its top bit
    #: flipped. Both steps run at C speed; the obvious per-sample loop costs
    #: ~80k Python iterations an utterance and is felt as latency.
    _FLIP = bytes(b ^ 0x80 for b in range(256))

    @classmethod
    def _to16(cls, pcm8):
        out = bytearray(len(pcm8) * 2)
        out[1::2] = pcm8.translate(cls._FLIP)
        return bytes(out)

    # -- NVDA interface ----------------------------------------------------
    def speak(self, speechSequence):
        items = []
        for item in speechSequence:
            if isinstance(item, str):
                items.append(("text", item))
            elif isinstance(item, speech.commands.IndexCommand):
                items.append(("index", item.index))
        self._queue.put((items, time.perf_counter()))

    def cancel(self):
        """Discard what is queued and stop what is sounding.

        Runs on NVDA's MAIN thread, which is also the thread that turns
        application typedCharacter events into speech. Anything slow here
        stalls those events, and they then arrive in a batch with the next
        keystroke -- which is what "press space three times and hear
        'space space space I'" looks like. So it is timed.
        """
        t0 = time.perf_counter()
        for q in (self._queue, self._audioQueue):
            while True:
                try:
                    q.get_nowait()
                except queue.Empty:
                    break
        # Read it once. The worker may close and clear it at any moment, and
        # `if self._engine: self._engine.stop()` can be None by the second half.
        eng = self._engine
        if eng is not None:
            # `stop()` is the ONE engine call this thread may make, and each
            # engine decides what it can safely do here. `.sp` writes a single
            # byte into emulated memory; MacinTalk 2 has no equivalent and
            # deliberately does nothing, because a component call would drive
            # the 68000 while the worker is also driving it. See
            # macintalk2.Engine.stop. Both are no-ops on a closed engine.
            eng.stop()
        # ALWAYS stop the player. This was once gated on a flag meant to avoid
        # restarting the output stream needlessly -- but that flag tracked the
        # worker being busy, not the player having audio, and the worker goes
        # idle 50 ms after the last item while the sound is still playing. So
        # by the time a keystroke arrived the gate was shut and cancel did
        # nothing: speech carried on after Tab was released, and "copy" queued
        # up behind "178777 characters selected" instead of interrupting it.
        #
        # Interrupting is the entire job of cancel(). The stream-restart cost
        # was a hypothesis; the broken interruption was observed.
        self._audioOut = False
        tStop = time.perf_counter()
        try:
            self._player.stop()
        except Exception:
            pass
        now = time.perf_counter()
        if (now - t0) * 1000 >= 15:
            log.info("MacinTalk voices: cancel took %.0f ms on the main thread "
                     "(player.stop %.0f ms)"
                     % ((now - t0) * 1000, (now - tStop) * 1000))

    def pause(self, switch):
        try:
            self._player.pause(switch)
        except Exception:
            pass

    def terminate(self):
        """Stop the threads, then let the worker close the engine on its way out.

        Closing it from here is the same race as issue #1 and a worse one:
        `close()` is a component call *and* unloads the host DLL, so a worker
        still inside `speak()` would be executing code that had just been
        unmapped. The worker owns the engine for the whole of its life,
        including the end of it -- see `_run`.
        """
        self._stopped = True
        self.cancel()
        self._queue.put(None)
        self._audioQueue.put(None)
        # Long enough for a render to finish (15-150 ms) with room to spare.
        # If it does not come back it is wedged, and leaking one engine is far
        # better than unloading a DLL underneath a running thread.
        self._worker.join(timeout=2.0)
        if self._worker.is_alive():
            log.warning("MacinTalk voices: the worker did not stop; "
                        "leaving the engine open")
        try:
            self._player.close()
        except Exception:
            pass

    # -- settings ----------------------------------------------------------
    def _get_rate(self):
        return self._rate

    def _set_rate(self, value):
        self._rate = max(0, min(100, int(value)))

    def _get_pitch(self):
        return self._pitch

    def _set_pitch(self, value):
        self._pitch = max(0, min(100, int(value)))

    def _get_numberWords(self):
        return self._numberWords

    def _set_numberWords(self, value):
        """Takes effect on the next utterance, not this one.

        The engine reads `number_mode` while translating, and translation
        happens on the worker thread, so there is nothing to flush here -- but
        also nothing to interrupt. Changing a setting must never cut off what
        is currently being spoken.
        """
        self._numberWords = bool(value)
        if self._engine is not None:
            self._engine.number_mode = "words" if value else "digits"

    def _get_availableVoices(self):
        from collections import OrderedDict
        out = OrderedDict()
        for vid, label, kind, payload in self._catalogue():
            out[vid] = VoiceInfo(vid, label, language=_language(kind, payload))
        return out

    def _catalogue(self):
        """Cached, because NVDA asks for the voice list very often and this
        walks the ROM folder and parses every `ttvd` it finds."""
        if self._voiceCatalogue is None:
            self._voiceCatalogue = _catalogue()
        return self._voiceCatalogue

    def _entry(self, vid=None):
        vid = vid or self._voiceId
        for e in self._catalogue():
            if e[0] == vid:
                return e
        cat = self._catalogue()
        return cat[0] if cat else None

    def _get_voice(self):
        return self._voiceId

    def _set_voice(self, value):
        """Record the choice. Applying it is the worker's job -- see `_sync`.

        This runs on NVDA's MAIN thread. It used to call `select()` here, which
        for MacinTalk 2 is a component call, and crossing between engines it
        called `close()`, which is a component call plus a DLL unload -- both
        while the worker might be inside `speak()`. That is issue #1: buzzing
        and popping that persists for every later utterance, because what is
        corrupted is the emulated CPU rather than one utterance.

        So nothing here touches the engine. Assigning `_voiceId` is a single
        reference store, which is atomic, and the worker reconciles against it
        before it renders anything.
        """
        want = self._entry(value)
        if want is None or want[0] == self._voiceId:
            return
        self._voiceId = want[0]
        # A different voice deserves a fresh attempt: the last one may have
        # failed for reasons that were about that voice and not this one.
        self._engineError = None

    def _baseHz(self):
        e = self._entry()
        if e is not None and e[2] == "sp":
            return e[3]
        return 110

    #: Twelve units to the octave, 60 at middle C: 'pbas' is a musical scale,
    #: and MacinTalk 2, 3 and Pro all read it the same way.
    _PITCH_SEMITONES = 12

    def _pitchTenths(self):
        """NVDA's 0-100 as tenths of a semitone either side of the voice's own.

        An offset, not an absolute: Votron sits at 38 and Mariel at 61, more
        than an octave apart, so 50 on the slider has to mean "this voice as it
        was recorded" rather than a fixed frequency.
        """
        return int(round((self._pitch - 50) * self._PITCH_SEMITONES * 10 / 50.0))

    def _applySettings(self, eng):
        self._engineRate = int(
            _RATE_MIN * (_RATE_MAX / _RATE_MIN) ** (self._rate / 100.0))
        eng.set_rate(self._engineRate)
        if self._engineKind == "sp":
            eng.set_voice(self._baseHz() * (0.5 + self._pitch / 100.0))
        elif hasattr(eng, "set_pitch"):
            # The component engines have a voice of their own and take pitch as
            # an offset from it. MacinTalk 2's `set_pitch` is inert by
            # measurement (see macintalk2.Engine.set_voice), so this is the
            # same silence it has always given there.
            eng.set_pitch(self._pitchTenths())

    # -- the threads -------------------------------------------------------
    #
    # Everything from here down runs on the worker, and everything that drives
    # the 68000 lives here for that reason. See rule 4 at the top of the file.

    def _sync(self):
        """Make the live engine match the voice the user has chosen. -> engine.

        Called before every utterance. It compares state rather than replaying
        events, so it is idempotent, it converges no matter when the user's
        change lands, and -- unlike an item queued behind the speech -- it
        cannot be swallowed by the `cancel()` that NVDA issues before it speaks
        the confirmation of a settings change.
        """
        entry = self._entry()
        if entry is None:
            return self._ensureEngine()          # reports the missing ROM
        if self._engine is not None and self._engineKind != entry[2]:
            # Crossing between engines. osp_init() resets the emulator's
            # globals, so two cannot be live at once: the old one has to go,
            # and it has to go from this thread.
            self._closeEngine()
        eng = self._ensureEngine()
        if eng is None:
            return None
        kind = entry[2]
        if kind == "gala":
            # **MacinTalk Pro holds one voice, not all of them.** The host has
            # 64 resource slots, Pro itself takes 50 and a voice another ten,
            # so a second voice does not fit. Changing voice means rebuilding,
            # which is the same thing crossing between engines does.
            want, cur = entry[3], getattr(eng, "voice", None)
            if cur is not None and (cur.creator, cur.id) != (want.creator,
                                                             want.id):
                self._closeEngine()
                eng = self._ensureEngine()
            return eng
        if kind not in ("mtk2", "mtk3"):
            return eng                           # `.sp` has one voice per id
        want, cur = entry[3], getattr(eng, "voice", None)
        if cur is not None and (cur.creator, cur.id) == (want.creator, want.id):
            return eng
        # MacinTalk 2 changes voice in place: every voice it has is already
        # registered, so this is one SetSpeechInfo('cvox') rather than a
        # rebuild. See macintalk2.Engine.select.
        if eng.select(want):
            self._voiceRefused = None
        elif self._voiceRefused != entry[0]:
            # A refusal leaves the previous voice in place, which is the right
            # failure -- speaking in the wrong voice beats silence. Said once
            # and not once per utterance, because we will try again for each.
            self._voiceRefused = entry[0]
            log.warning("MacinTalk voices: the engine refused voice %r" % entry[0])
        return eng

    def _closeEngine(self):
        """Retire the live engine. Worker thread only, or after it has stopped.

        `close()` unloads the host DLL as well as closing the component, which
        is why this may not happen while a render might be in flight.
        """
        eng, self._engine = self._engine, None
        self._engineKind = None
        self._engineError = None
        self._voiceRefused = None
        if eng is None:
            return
        try:
            eng.close()
        except Exception:
            log.error("MacinTalk voices: closing the engine failed", exc_info=True)

    def _ensureEngine(self):
        if self._engine is not None or self._engineError is not None:
            return self._engine
        entry = self._entry()
        if entry is None:
            self._engineError = "ROM not present"
            log.warning("MacinTalk voices: no engine available.\n" + rom.describe())
            return None
        kind, payload = entry[2], entry[3]
        try:
            if kind == "mtk2":
                from _macintalkvoices import macintalk2
                files, allv = macintalk2.find(rom.search_roots())
                self._engine = macintalk2.Engine(files, allv, payload)
            elif kind == "mtk3":
                from _macintalkvoices import macintalk3
                folder, allv = macintalk3.find(rom.search_roots())
                self._engine = macintalk3.Engine(folder, allv, payload)
            elif kind == "gala":
                from _macintalkvoices import macintalkpro
                # Each Pro synthesiser keeps its own folder: both carry a
                # `rsrcfork.bin`, so English's must not stand in for
                # Spanish's. The voice's creator decides which.
                folder = macintalkpro.engine_dir(rom.search_roots(),
                                                 payload.creator)
                _f, allv = macintalkpro.find(rom.search_roots())
                self._engine = macintalkpro.Engine(folder, allv, payload)
            else:
                found, _missing = rom.find()
                from _macintalkvoices import engine as engine_mod
                self._engine = engine_mod.Engine(found)
            self._engine.number_mode = (
                "words" if self._numberWords else "digits")
            self._engineKind = kind
        except Exception:
            self._engineError = "engine failed to start"
            log.error("MacinTalk voices: %s engine failed to start" % kind,
                      exc_info=True)
        return self._engine

    def _report(self):
        now = time.perf_counter()
        if now - self._lastReport < 2.0:
            return
        self._lastReport = now
        log.info("MacinTalk voices: spoken %d, rendered-empty %d"
                 % (self._nSpoken, self._nEmpty))

    def _feed(self):
        """Push each utterance to the player in one call, on its own thread.

        Nothing is discarded here. cancel() empties this queue itself and stops
        the player, which flushes the device and releases a blocking feed at
        the same time.
        """
        while not self._stopped:
            item = self._audioQueue.get()
            if item is None:
                return
            try:
                self._player.feed(item)
            except Exception:
                log.error("MacinTalk voices: feeding audio failed", exc_info=True)

    def _run(self):
        """Render queued speech, and close the engine on the way out.

        The close belongs here rather than in `terminate()` because it is the
        one place that can be sure no render is in flight -- there is no other
        thread to be inside `speak()`. `finally`, so it also happens if the
        loop dies of something unforeseen.
        """
        try:
            self._render()
        finally:
            self._closeEngine()

    def _render(self):
        """Render queued speech and hand the audio to the feeder."""
        pending = False
        while not self._stopped:
            try:
                # Poll while audio is outstanding so new speech is picked up at
                # once; block outright when there is nothing to wait for.
                item = (self._queue.get(timeout=0.05) if pending
                        else self._queue.get())
            except queue.Empty:
                self._audioOut = False
                synthDoneSpeaking.notify(synth=self)
                pending = False
                continue

            if item is None:
                return
            items, queuedAt = item
            eng = self._sync()
            if eng is None:
                synthDoneSpeaking.notify(synth=self)
                continue
            try:
                self._applySettings(eng)
                for kind, value in items:
                    if kind == "index":
                        synthIndexReached.notify(synth=self, index=value)
                        continue
                    t0 = time.perf_counter()
                    phonemes = eng.translate(value)
                    t1 = time.perf_counter()
                    pcm = eng.speak(phonemes)
                    t2 = time.perf_counter()
                    if not pcm:
                        self._nEmpty += 1
                        self._report()
                        continue
                    self._nSpoken += 1
                    self._audioOut = True
                    self._audioQueue.put(self._to16(pcm))
                    pending = True
                    total = (time.perf_counter() - queuedAt) * 1000
                    if total >= 60:
                        log.info(
                            "MacinTalk voices: %.0f ms for %r -> %r "
                            "(wait %.0f, translate %.0f, synth %.0f;"
                            " %.2f s audio, rate %d)"
                            % (total, value[:24], phonemes[:40],
                               (t0 - queuedAt) * 1000, (t1 - t0) * 1000,
                               (t2 - t1) * 1000,
                               len(pcm) / 22254.5454, self._engineRate))
            except Exception:
                log.error("MacinTalk voices: speech failed", exc_info=True)
