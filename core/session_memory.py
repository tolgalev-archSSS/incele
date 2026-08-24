"""
6. Oturum İçi Hafıza
---------------------
Boş konuşma geçmişi burada hazırlanır. Yalnızca bu çalışma anı
(program açıkken) için tutulur; kapanışta persistent_memory'ye
özetlenerek aktarılır.

İki karar burada gömülüdür:

1) TEK SİSTEM MESAJI. Sistem prompt'u, donanım profili ve önceki oturum
   özeti ayrı ayrı `system` mesajları olarak değil, TEK bir `system`
   mesajı içinde birleştirilerek gönderilir. Bazı sohbet şablonları
   birden fazla system mesajını sessizce yutar ya da tuhaf işler;
   birleştirmek her şablonda güvenlidir ve hiçbir bilgi kaybettirmez.

2) BAĞLAM KIRPMASI. Modele gönderilen mesaj listesi sınırsız büyüyemez
   (yerel modellerin penceresi küçüktür). `as_list()` kırpılmış listeyi
   döndürür — modele giden budur. `full_history()` ise hiç kırpmaz —
   kapanışta yazılan özet bunu kullanır, yani KAYIT hiçbir şey
   kaybetmez, yalnızca modelin gördüğü pencere sınırlıdır.
"""

import logging
from typing import Dict, List, Optional

logger = logging.getLogger("govde")

DEFAULT_MAX_TURNS = 40
DEFAULT_MAX_CHARS = 12000


class SessionMemory:
    def __init__(
        self,
        system_prompt: Optional[str] = None,
        max_turns: int = DEFAULT_MAX_TURNS,
        max_chars: int = DEFAULT_MAX_CHARS,
    ):
        self._system_parts: List[str] = []
        self._turns: List[dict] = []
        self.max_turns = max_turns
        self.max_chars = max_chars
        if system_prompt:
            self._system_parts.append(system_prompt)
        logger.info(
            "Oturum içi hafıza hazır (boş) — pencere: %s mesaj / %s karakter.",
            max_turns,
            max_chars,
        )

    # ------------------------------------------------------------------ #
    # Yazma
    # ------------------------------------------------------------------ #

    def add_system(self, content: str) -> None:
        """
        Ek sistem bağlamı ekler (örn. donanım profili, önceki oturum özeti).
        Tek system mesajının bir parçası olur, ayrı bir mesaj açmaz.
        """
        if content and content.strip():
            self._system_parts.append(content.strip())

    def add_user(self, content: str) -> None:
        self._turns.append({"role": "user", "content": content})

    def add_assistant(self, content: str) -> None:
        self._turns.append({"role": "assistant", "content": content})

    def drop_last_user(self) -> None:
        """
        Cevaplanamamış (iptal edilmiş ya da hata almış) son kullanıcı
        mesajını geçmişten çıkarır — böylece konuşma geçmişinde karşılığı
        olmayan sarkan bir mesaj kalmaz.
        """
        if self._turns and self._turns[-1]["role"] == "user":
            self._turns.pop()

    # ------------------------------------------------------------------ #
    # Okuma
    # ------------------------------------------------------------------ #

    def system_message(self) -> Optional[dict]:
        if not self._system_parts:
            return None
        return {"role": "system", "content": "\n\n".join(self._system_parts)}

    def as_list(self) -> List[dict]:
        """Modele giden liste: tek system mesajı + kırpılmış konuşma."""
        messages = []
        system = self.system_message()
        if system:
            messages.append(system)
        messages.extend(self._trimmed_turns())
        return messages

    def full_history(self) -> List[dict]:
        """Kırpılmamış tam geçmiş. Kapanış özeti bunu kullanır."""
        messages = []
        system = self.system_message()
        if system:
            messages.append(system)
        messages.extend(self._turns)
        return messages

    def _trimmed_turns(self) -> List[dict]:
        kept: List[dict] = []
        total = 0
        for msg in reversed(self._turns):
            if len(kept) >= self.max_turns:
                break
            size = len(msg["content"])
            if kept and total + size > self.max_chars:
                break
            kept.append(msg)
            total += size
        kept.reverse()
        # Pencere bir asistan cevabıyla başlamasın; sorusu görünmeyen bir
        # cevap modeli yanıltır.
        while kept and kept[0]["role"] == "assistant":
            kept.pop(0)
        return kept

    def is_empty(self) -> bool:
        return not self._turns

    def first_user_message(self) -> Optional[str]:
        for msg in self._turns:
            if msg["role"] == "user":
                return msg["content"]
        return None

    def stats(self) -> Dict[str, int]:
        trimmed = self._trimmed_turns()
        system = self.system_message()
        return {
            "toplam_mesaj": len(self._turns),
            "pencerede": len(trimmed),
            "pencere_karakter": sum(len(m["content"]) for m in trimmed),
            "sistem_karakter": len(system["content"]) if system else 0,
        }
