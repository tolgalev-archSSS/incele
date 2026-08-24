"""
Bölüm 4 — Genişleme Noktası (Slot)
-----------------------------------
    Kullanıcı ──► Gövde ──► [ slot zinciri ] ──► Model ──► Gövde ──► Kullanıcı

Bu dosya slot'u DOLDURMAZ. Yalnızca slot'a takılacak şeyin sözleşmesini
tanımlar. Bugün tek takılı olan `Dispatcher`'dır (`bootstrap.py`,
`pipeline.register_slot_handler(dispatcher)`, Bölüm 17) — Node ve
Plugin seçimi bu sözleşme üzerinden akıyor.

Sözleşme neden bu şekilde:

- `before_model` `None` dönerse akış normal devam eder, mesaj modele
  gider. Bugünkü davranış budur — slot boş.
- `before_model` bir metin dönerse model HİÇ çağrılmaz ve o metin cevap
  olur. Bir Node "girdi alır, iş yapar, çıktı üretir" (Bölüm 5); bir
  Node'un sonucu modele enjekte edilecek bir mesaj değil, işin kendisidir.
- `after_model` modelin cevabını görür. Bölüm 13.3'teki "bir Node'un
  çıktısı planı değiştirebilir" durumunun görülebileceği tek nokta budur.

İKİ TÜR ORGAN — ÖNEMLİ AYRIM
-----------------------------
Bölüm 5 organı "dışarıdan içeriye" diye tanımlar. Slot ise istek
yolundadır: yalnızca kullanıcı bir mesaj gönderdiğinde çalışır. Bu
yüzden organların hepsi buraya takılamaz:

  * Sorulunca bakan organ (örn. "ekranda ne var?"): slot'a takılır,
    `ctx.extra_context`'e yazar, `None` döner. Yön uyar.

  * Sürekli dinleyen organ (örn. mikrofon): slot'a TAKILAMAZ, çünkü
    ortada bir istek yokken sinyal üretir. Bunun yeri gövdenin girdi
    kapısıdır — bir mesajı kendisi başlatabilmelidir. Bugün o kapının
    tek sakini terminaldir (`io_interface`); yani terminal aslında
    gövdenin ilk organıdır. İkinci bir girdi kaynağı eklendiğinde
    kendi thread'inde çalışmalıdır, yoksa sohbeti bekletir.

Bu ayrım kasma sorununun da cevabıdır: sürekli çalışan iş istek yoluna
konursa kullanıcıyı bekletir; ayrı kapıda tutulursa bekletmez.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class SlotContext:
    """Slot'a takılan şeyin gördüğü her şey. Gövde tarafından doldurulur."""

    user_input: str
    messages: List[dict]
    extra_context: List[str] = field(default_factory=list)


class SlotHandler:
    """
    Slot'a takılacak şeylerin temel sınıfı. İkisi de varsayılan olarak
    hiçbir şey yapmaz; ileride eklenecek parça yalnızca ihtiyacı olanı
    ezer.
    """

    name: str = "isimsiz"

    def before_model(self, ctx: SlotContext) -> Optional[str]:
        """None -> akış modele devam eder. Metin -> model çağrılmaz."""
        return None

    def after_model(self, ctx: SlotContext, reply: str) -> str:
        """Modelin cevabını görür, istersen değiştirir. Varsayılan: dokunmaz."""
        return reply
