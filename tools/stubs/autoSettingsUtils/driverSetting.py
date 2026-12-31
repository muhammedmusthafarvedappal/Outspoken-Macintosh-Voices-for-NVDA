class BooleanDriverSetting(object):
    def __init__(self, id, displayName, defaultVal=False, **kwargs):
        self.id = id
        self.displayName = displayName
        self.defaultVal = defaultVal


class NumericDriverSetting(object):
    def __init__(self, id, displayName, defaultVal=50, minVal=0, maxVal=100,
                 minStep=1, availableInSettingsRing=False, **kwargs):
        self.id = id
        self.displayName = displayName
        self.defaultVal = defaultVal
        self.minVal = minVal
        self.maxVal = maxVal
        self.minStep = minStep
        self.availableInSettingsRing = availableInSettingsRing
