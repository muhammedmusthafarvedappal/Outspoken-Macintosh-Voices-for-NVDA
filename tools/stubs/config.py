class _Conf(dict):
    def __missing__(self, key):
        self[key] = _Conf()
        return self[key]


conf = _Conf()
conf["audio"] = _Conf(outputDevice=None)
conf["speech"] = _Conf(outputDevice=None)
