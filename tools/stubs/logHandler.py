class _Log(object):
    def _p(self, level, msg, *a, **k):
        print("[%s] %s" % (level, msg))
        if k.get("exc_info"):
            import traceback
            traceback.print_exc()

    def debug(self, msg, *a, **k): self._p("debug", msg)
    def info(self, msg, *a, **k): self._p("info", msg)
    def warning(self, msg, *a, **k): self._p("warning", msg)
    def error(self, msg, *a, **k): self._p("error", msg)


log = _Log()
