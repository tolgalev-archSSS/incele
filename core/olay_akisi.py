"""
Olay Akışı — "takıldı mı?" hissini önleyen şey
------------------------------------------------
Gövde bir işi yaparken kullanıcı boş ekrana bakıyor. Model 20 saniye
düşünürken hiçbir şey olmuyormuş gibi görünüyor.

Bu modül, gövdenin zaten ürettiği sinyalleri (plan kuruldu, şu Node
çalışıyor, şu kadar sürdü) arayüze akıtır. Yeni sinyal üretmez —
günlüğe yazılan ne varsa aynısı buraya da düşer.

TASARIM
-------
Halka tampon: son N olay bellekte tutulur. Arayüz belirli aralıklarla
"benden sonrakiler ne?" diye sorar (`?sonra=<sira>`). Uzun bağlantı
(SSE/WebSocket) yerine bu seçildi çünkü:
  - `http.server` ile uzun bağlantı thread tüketir
  - kopan bağlantıyı yeniden kurmak sorgulamada bedava
  - sıra numarası sayesinde hiçbir olay atlanmaz

Olaylar KAYIT DEĞİLDİR: kalıcı kayıt `gunluk/` altındadır. Burası
yalnızca "şu an ne oluyor" penceresidir; program kapanınca gider.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from typing import Dict, List

AZAMI_OLAY = 200          # bundan eskisi düşer
AZAMI_METIN = 400         # tek olayda saklanacak azami karakter


class OlayAkisi:
    def __init__(self, azami: int = AZAMI_OLAY):
        self._olaylar: deque = deque(maxlen=azami)
        self._sira = 0
        self._kilit = threading.Lock()

    def ekle(self, tur: str, metin: str, sure: float = 0.0) -> None:
        """
        tur: 'adim' | 'bilgi' | 'hata' | 'siz' | 'govde'
        Arayüz bunlara göre renk/biçim seçer.
        """
        metin = (metin or "").strip()
        if not metin:
            return
        if len(metin) > AZAMI_METIN:
            metin = metin[:AZAMI_METIN] + "…"
        with self._kilit:
            self._sira += 1
            self._olaylar.append(
                {
                    "sira": self._sira,
                    "tur": tur,
                    "metin": metin,
                    "sure": round(sure, 1) if sure else 0,
                    "saat": time.strftime("%H:%M:%S"),
                }
            )

    def sonrasi(self, sira: int = 0) -> Dict:
        """Verilen sıradan sonraki olaylar. Hiçbiri atlanmaz."""
        with self._kilit:
            yeni = [o for o in self._olaylar if o["sira"] > sira]
            return {"olaylar": yeni, "son_sira": self._sira}

    def temizle(self) -> None:
        with self._kilit:
            self._olaylar.clear()

    @property
    def sayi(self) -> int:
        return len(self._olaylar)
