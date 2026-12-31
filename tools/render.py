# Drive the add-on's real synth driver outside NVDA and measure what it renders.
import array
import math
import os
import sys
import time
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.environ.get("ADDON_DIR") or os.path.join(os.path.dirname(HERE), "addon")
sys.path.insert(0, os.path.join(HERE, "stubs"))
sys.path.insert(0, os.path.join(ADDON, "synthDrivers"))
sys.path.insert(0, os.path.join(ADDON, "synthDrivers", "_outspoken"))

OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)

import nvwave                                                  # noqa: E402
import synthDriverHandler                                      # noqa: E402

import osp                                                     # noqa: E402

#: Point the harness at a host build other than the one beside the driver --
#: on Linux, `OSP_HOST_LIB=/path/to/libosp_host.so`, built with the project's
#: `build_linux.sh`. It is the same C source as the Windows DLL, which is why
#: measuring here says what the DLL does.
if os.environ.get("OSP_HOST_LIB"):
    osp.DLL = os.environ["OSP_HOST_LIB"]

import outspoken                                               # noqa: E402
import rom                                                     # noqa: E402


def stats(pcm16, rate):
    """Measure 16-bit signed mono PCM."""
    a = array.array("h")
    a.frombytes(pcm16)
    if not a:
        return dict(samples=0, seconds=0.0, peak=0, peak_db=None,
                    rms_db=None, silent=1.0, clipped=0, rate=rate)
    peak = max(abs(min(a)), abs(max(a)))
    sq = 0
    for v in a:
        sq += v * v
    rms = math.sqrt(sq / len(a))
    near = sum(1 for v in a if abs(v) < 33)
    return dict(samples=len(a), seconds=len(a) / float(rate), peak=peak,
                peak_db=(20 * math.log10(peak / 32768.0)) if peak else None,
                rms_db=(20 * math.log10(rms / 32768.0)) if rms else None,
                silent=near / float(len(a)),
                clipped=sum(1 for v in a if abs(v) >= 32760), rate=rate)


def write_wav(path, pcm16, rate):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm16)


def render(driver, text, name, rate=22254):
    before = synthDriverHandler.synthDoneSpeaking.count
    nvwave.take()
    driver.speak([text])
    deadline = time.time() + 30
    while synthDriverHandler.synthDoneSpeaking.count == before:
        if time.time() > deadline:
            print("  !! timed out waiting for %r" % text)
            break
        time.sleep(0.01)
    pcm = nvwave.take()
    if pcm:
        write_wav(os.path.join(OUT, name + ".wav"), pcm, rate)
    return stats(pcm, rate)


def main():
    print("python", sys.version.replace("\n", " "))
    print("driver file:", outspoken.__file__)
    print("ROM roots:", rom.search_roots())
    found, missing = rom.find()
    print("ROM files found:", sorted(found))
    print("ROM files missing:", missing)

    print("\ncheck() ->", outspoken.SynthDriver.check())

    d = outspoken.SynthDriver()
    voices = d._get_availableVoices()
    print("\nvoices offered: %d" % len(voices))
    for vid, info in voices.items():
        print("   %-14s %s" % (vid, info.displayName))

    print("\n--- one phrase per voice (rate 50, pitch 50) ---")
    phrase = "Hello, this is MacinTalk."
    #: The Spanish voices get Spanish, because that is the claim being tested:
    #: a Spanish voice reading English proves nothing about its letter-to-sound
    #: rules. Carlos and Catalina are the only ones tagged `es`.
    phrase_es = "Hola, buenos días. Tengo 25 años y hablo español."
    rows = []
    silent = []
    for vid, info in voices.items():
        lang = (getattr(info, "language", None) or "en")
        text = phrase_es if lang.startswith("es") else phrase
        d._set_voice(vid)
        d._set_rate(50)
        d._set_pitch(50)
        t0 = time.time()
        st = render(d, text, "voice_%s" % vid.replace(":", "_").replace(".", "").replace(" ", "_"))
        took = (time.time() - t0) * 1000
        rows.append((vid, st, took))
        bad = st["samples"] < 2000 or st["peak"] < 500
        if bad:
            silent.append(vid)
        print("   %-14s %-26s %5.2f s  peak %6d (%.1f dBFS)  rms %.1f dBFS  "
              "near-silent %4.1f%%  clipped %d  render %.0f ms%s"
              % (vid, info.displayName, st["seconds"], st["peak"],
                 st["peak_db"] if st["peak_db"] is not None else -99,
                 st["rms_db"] if st["rms_db"] is not None else -99,
                 st["silent"] * 100, st["clipped"], took,
                 "   <-- SILENT" if bad else ""))
    print("   %d voices offered, %d rendered audio%s"
          % (len(voices), len(voices) - len(silent),
             "" if not silent else ", SILENT: " + ", ".join(silent)))

    print("\n--- crossing between engines, and back ---")
    for vid in ("male", "mtk2:Ben", "mtk3:Fred", "gala:Bruce", "cami:Carlos",
                "gala:Victoria", "mtk3:Zarvox", "cami:Catalina", "female"):
        if vid not in voices:
            continue
        d._set_voice(vid)
        d._set_rate(50)
        d._set_pitch(50)
        text = phrase_es if (getattr(voices[vid], "language", "") or "").startswith("es") else phrase
        st = render(d, text, "switch_" + vid.replace(":", "_"))
        print("   %-14s %5.2f s  peak %6d" % (vid, st["seconds"], st["peak"]))

    print("\n--- rate sweep, voice mtk2:Ben ---")
    d._set_voice("mtk2:Ben")
    for r in (0, 25, 50, 75, 100):
        d._set_rate(r)
        st = render(d, "The quick brown fox jumps over the lazy dog.",
                    "rate_%03d" % r)
        print("   rate %3d -> engine %4d : %5.2f s, peak %d (%.1f dBFS), "
              "clipped %d" % (r, d._engineRate, st["seconds"], st["peak"],
                              st["peak_db"] if st["peak_db"] is not None else -99,
                              st["clipped"]))

    print("\n--- pitch sweep, voice male (MacinTalk 1) ---")
    d._set_voice("male")
    for p in (0, 50, 100):
        d._set_pitch(p)
        d._set_rate(50)
        st = render(d, "Pitch test.", "pitch_%03d" % p)
        print("   pitch %3d : %5.2f s, peak %d" % (p, st["seconds"], st["peak"]))

    print("\n--- numbers as words / digits ---")
    d._set_voice("mtk2:Ben")
    d._set_rate(50)
    d._set_pitch(50)
    d._set_numberWords(True)
    a = render(d, "Order 30 items by 9 45.", "numbers_words")
    d._set_numberWords(False)
    b = render(d, "Order 30 items by 9 45.", "numbers_digits")
    print("   words  %5.2f s" % a["seconds"])
    print("   digits %5.2f s" % b["seconds"])

    print("\n--- pitch on each engine (fundamental, by measurement) ---")
    for vid in ("mtk3:Fred", "gala:Agnes", "cami:Carlos"):
        if vid not in voices:
            continue
        for p in (0, 50, 100):
            d._set_voice(vid)
            d._set_rate(50)
            d._set_pitch(p)
            text = phrase_es if (getattr(voices[vid], "language", "") or "").startswith("es") else phrase
            st = render(d, text, "pitch_%s_%03d" % (vid.replace(":", "_"), p))
            print("   %-14s pitch %3d : %5.2f s, peak %d"
                  % (vid, p, st["seconds"], st["peak"]))

    print("\n--- three phrases in a row, one voice (latency) ---")
    d._set_voice("mtk2:Ben")
    for text in ("File", "Edit", "View"):
        t0 = time.time()
        st = render(d, text, "short_" + text.lower())
        print("   %-5r %5.2f s audio, peak %d, %.0f ms wall"
              % (text, st["seconds"], st["peak"], (time.time() - t0) * 1000))

    d.terminate()
    print("\ndone")


if __name__ == "__main__":
    main()
