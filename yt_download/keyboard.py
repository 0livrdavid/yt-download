"""Leitura de teclas compartilhada entre o prompt e os painéis."""
import codecs
import os
import sys
import time
from contextlib import contextmanager


class KeyReader:
    # Um Esc seguido de texto pode atravessar a troca entre dois painéis.
    _pending = {}

    def __enter__(self):
        if os.name != "nt":
            import termios
            import tty

            self.fd = sys.stdin.fileno()
            self.settings = termios.tcgetattr(self.fd)
            self.decoder = codecs.getincrementaldecoder(sys.stdin.encoding or "utf-8")("replace")
            tty.setcbreak(self.fd, termios.TCSANOW)
        return self

    def __exit__(self, *args):
        if os.name != "nt":
            import termios
            termios.tcsetattr(self.fd, termios.TCSANOW, self.settings)

    @contextmanager
    def suspend_input(self):
        self.__exit__()
        try:
            yield
        finally:
            self.__enter__()

    def read_key(self, timeout=None):
        if os.name == "nt":
            import msvcrt
            if timeout is not None:
                deadline = time.monotonic() + timeout
                while not msvcrt.kbhit():
                    if time.monotonic() >= deadline:
                        return None
                    time.sleep(0.01)
            key = msvcrt.getwch()
            if key in ("\x00", "\xe0"):
                return {"H": "up", "P": "down", "K": "left", "M": "right"}.get(msvcrt.getwch(), "")
        else:
            import select
            if self.fd not in self._pending and timeout is not None and not select.select([self.fd], [], [], timeout)[0]:
                return None
            # Use o mesmo descritor sem buffer para select e leitura, inclusive ao colar.
            key = ""
            while not key:
                data = self._pending.pop(self.fd, None) or os.read(self.fd, 1)
                if not data:
                    raise KeyboardInterrupt
                key = self.decoder.decode(data)
            if key == "\x1b":
                # Uma seta começa com Esc. Um Esc isolado nunca deve aguardar outra tecla.
                if not select.select([self.fd], [], [], 0.045)[0]:
                    return "esc"
                prefix = os.read(self.fd, 1)
                if prefix not in (b"[", b"O"):
                    self._pending[self.fd] = prefix
                    return "esc"
                while select.select([self.fd], [], [], 0.045)[0]:
                    end = os.read(self.fd, 1)
                    if not end or end >= b"@":
                        return {b"A": "up", b"B": "down", b"C": "right", b"D": "left"}.get(end, "")
                return "esc"
        if key in ("\x03", "\x04"):
            raise KeyboardInterrupt
        return {"\r": "enter", "\n": "enter", "\x1b": "esc",
                "\x7f": "backspace", "\b": "backspace"}.get(key, key)
