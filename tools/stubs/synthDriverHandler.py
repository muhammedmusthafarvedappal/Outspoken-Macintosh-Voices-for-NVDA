import builtins
import nvwave

# NVDA makes `_` a builtin translation function.
builtins._ = lambda s: s


class _Notification(object):
    def __init__(self, name):
        self.name = name
        self.count = 0
        self.last = None

    def notify(self, **kwargs):
        self.count += 1
        self.last = kwargs


synthDoneSpeaking = _Notification("synthDoneSpeaking")
synthIndexReached = _Notification("synthIndexReached")


class VoiceInfo(object):
    def __init__(self, id, displayName, language=None):
        self.id = id
        self.displayName = displayName
        self.language = language

    def __repr__(self):
        return "VoiceInfo(%r, %r)" % (self.id, self.displayName)


class SynthDriver(object):
    """Just enough of NVDA's base class for the driver to construct."""

    name = ""
    description = ""

    @classmethod
    def VoiceSetting(cls):
        return ("voice", "Voice", "voice")

    @classmethod
    def RateSetting(cls):
        return ("rate", "Rate", "rate")

    @classmethod
    def PitchSetting(cls):
        return ("pitch", "Pitch", "pitch")

    def __init__(self):
        pass
