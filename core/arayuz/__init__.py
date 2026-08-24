"""
Arayüz paketi — gövdenin ikinci ön yüzü.

Terminal (`core/io_interface.py`) kalır, bu onun yerine geçmez.
Akış (`core/pipeline.py`), hafıza, Dispatcher ve Node defteri hiç
değişmez; arayüz onları dışarıdan kullanır.
"""

from .sunucu import Arayuz

__all__ = ["Arayuz"]
