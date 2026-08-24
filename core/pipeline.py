"""
Gövdenin Temel Akışı (Bölüm 1)
-------------------------------
    Kullanıcı mesaj gönderir
        -> Gövde alır
        -> [ boş slot ]
        -> Modele iletir
        -> Cevap gelir
        -> Gövde kullanıcıya döndürür

Bu dosya "gövdenin kendisi"dir. `io_interface` yalnızca terminaldir
(Bölüm 7, adım 8); akışın nerede olduğu arayüzden bağımsızdır. İleride
terminal yerine başka bir arayüz gelirse bu akış aynı kalır.

Slot burada durur — modelin içinde değil, modelin önünde (Bölüm 4).
"""

import logging
import threading
from typing import Callable, List, Optional

from .model_client import ModelClient
from .session_memory import SessionMemory
from .slot import SlotContext, SlotHandler

logger = logging.getLogger("govde")

CANCEL_MARK = "\n\n_(cevap iptal edildi, yarım kaldı)_"


class Cancelled(Exception):
    """
    Kullanıcı cevap beklenirken isteği iptal etti (Ctrl+C).
    `partial`: iptal anına kadar ekrana yazılmış olan kısım.
    """

    def __init__(self, partial: str = ""):
        super().__init__("iptal edildi")
        self.partial = partial


class Pipeline:
    def __init__(
        self,
        model_client: ModelClient,
        session_memory: SessionMemory,
        gunluk=None,
    ):
        self.model_client = model_client
        self.session_memory = session_memory
        # Oturum günlüğü burada duruyor çünkü akış tek: terminal de
        # tarayıcı da buradan geçer, kayıt ikisini birden kapsar.
        self.gunluk = gunluk
        # Denetim bulgusu B-05: kilit yalnızca arayüzdeydi, terminal onu
        # hiç almıyordu. İki ön yüz aynı anda açıkken aynı SessionMemory
        # nesnesine eşzamanlı erişiliyor, `drop_last_user()` yanlış mesajı
        # silebiliyordu. Kilidin doğru sahibi akışın kendisidir: her ön
        # yüz buradan geçer.
        self._kilit = threading.RLock()
        # Slot bir LİSTEDİR: Dispatcher ile organların aynı deliği
        # paylaşabilmesi için. Şu an boş (Bölüm 4, Bölüm 6).
        self._slot_handlers: List[SlotHandler] = []

    def register_slot_handler(self, handler: SlotHandler) -> None:
        """
        Genişleme noktası (Bölüm 4). Şu an hiçbir yerden çağrılmıyor.

        Sıra önemlidir: `before_model` kayıt sırasıyla çalışır, ilk metin
        dönen zinciri keser (model çağrılmaz). `after_model` ters sırayla
        çalışır — dışarıdaki sarmalayıcı en son söz sahibi olur.
        """
        self._slot_handlers.append(handler)
        logger.info(
            "Slot'a takıldı (%d): %s",
            len(self._slot_handlers),
            getattr(handler, "name", handler),
        )

    @property
    def slot_handlers(self) -> List[SlotHandler]:
        return list(self._slot_handlers)

    @property
    def kilit(self):
        """Ön yüzler ve Node yürütücüsü aynı kilidi paylaşır."""
        return self._kilit

    def handle(
        self, user_input: str, on_token: Optional[Callable[[str], None]] = None
    ) -> str:
        with self._kilit:
            return self._handle(user_input, on_token)

    def _handle(
        self, user_input: str, on_token: Optional[Callable[[str], None]] = None
    ) -> str:
        ctx = SlotContext(
            user_input=user_input, messages=self.session_memory.as_list()
        )

        self.session_memory.add_user(user_input)
        if self.gunluk:
            self.gunluk.kullanici(user_input)
            # Sohbette de iç ses olsun: model 20 saniye düşünürken
            # ekranda hiçbir şey olmaması "takıldı" hissi veriyordu.
            self.gunluk.adim(
                "%s modeli düşünüyor…"
                % (getattr(self.model_client, "hafif_model", None) or "model")
            )

        # İptal anında ekrana ne yazıldığını bilmek için akışa kulak veriyoruz.
        seen: List[str] = []

        def tap(piece: str) -> None:
            seen.append(piece)
            on_token(piece)

        try:
            for handler in self._slot_handlers:
                early = handler.before_model(ctx)
                if early is not None:
                    # Slot'taki bir parça işi kendi bitirdi; model çağrılmaz.
                    logger.info(
                        "'%s' isteği kendisi karşıladı, model çağrılmadı.",
                        getattr(handler, "name", handler),
                    )
                    self.session_memory.add_assistant(early)
                    if self.gunluk:
                        self.gunluk.olay(
                            "'%s' isteği kendisi karşıladı, model çağrılmadı"
                            % getattr(handler, "name", handler)
                        )
                        self.gunluk.govde(early)
                    return early

            for extra in ctx.extra_context:
                self.session_memory.add_system(extra)

            reply = self.model_client.send(
                self.session_memory.as_list(),
                on_token=tap if on_token else None,
            )

            for handler in reversed(self._slot_handlers):
                reply = handler.after_model(ctx, reply)

        except KeyboardInterrupt as exc:
            # Cevap beklenirken iptal. Ekranda yarım bir cevap KALDIYSA onu
            # geçmişe de yazarız: kullanıcının gördüğü ile modelin gördüğü
            # aynı olmalı. Hiç yazı çıkmadıysa sarkan kullanıcı mesajını
            # düşürürüz.
            partial = "".join(seen).strip()
            if partial:
                self.session_memory.add_assistant(partial + CANCEL_MARK)
            else:
                self.session_memory.drop_last_user()
            raise Cancelled(partial) from exc
        except Exception:
            self.session_memory.drop_last_user()
            raise

        self.session_memory.add_assistant(reply)
        if self.gunluk:
            self.gunluk.govde(reply)
        return reply
