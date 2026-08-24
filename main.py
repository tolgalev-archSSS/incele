"""
Bu aşamanın tek hedefi (Bölüm 9):
Kullanıcıdan mesaj al -> yerel modele (Ollama) gönder -> cevabı döndür.
Bunu kararlı şekilde yap. Gerisi sonra gelir.
"""

import sys

from bootstrap import bootstrap


def _ensure_utf8_console() -> None:
    """
    Windows terminallerinde varsayılan kod sayfası Türkçe karakterlerde
    çökebiliyor. Desteklenmeyen bir karakter gövdeyi düşürmesin.
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass


if __name__ == "__main__":
    _ensure_utf8_console()
    bootstrap()
