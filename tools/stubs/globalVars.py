import os


class _Args(object):
    configPath = os.path.join(os.environ.get("USERPROFILE", "C:\\"), ".nvda")
    secure = False


appArgs = _Args()
