"""
5. Model İstemcisi
-------------------
Gövdenin dil modeline konuşabileceği TEK kapı burasıdır. Kapı sabittir:
mesaj gider, cevap gelir. Kapının arkasında hangi motorun durduğu
(Ollama, başka bir yerel motor, ileride bir bulut motoru) gövdeyi
ilgilendirmez — motor `core/saglayicilar/` altındadır (Bölüm 3).

Bu dosyada Ollama'ya özgü tek bir satır yoktur. Ollama ölürse ya da
daha iyisi çıkarsa değişecek yer burası değil, sağlayıcı dosyasıdır.

İki ağırlık, iki rol (Bölüm 15):
    hafif -> sohbet ve karar üretimi
    agir  -> derin düşünme gerektiren işler
Bugün yalnızca `hafif` kullanılır; `agir` Dispatcher'ı bekler.
"""

import logging
from typing import List, Optional

from .config import AGIR, HAFIF, Config
from .error_handling import ModelError, guarded
from .saglayicilar import TokenCallback, olustur

logger = logging.getLogger("govde")


class ModelClient:
    def __init__(self, config: Config, saglayici=None):
        self.config = config
        self.saglayici = saglayici or olustur(config)
        logger.info(
            "Model istemcisi hazır — motor=%s hafif=%s agir=%s stream=%s",
            self.saglayici.ad,
            config.hafif_model,
            config.agir_model or "(yok)",
            config.stream,
        )

    # ------------------------------------------------------------------ #

    @property
    def active(self) -> str:
        """Sohbette kullanılan model (Bölüm 11.1: sohbet hafif modeldir)."""
        return self.config.hafif_model

    def model_for(self, agirlik: str) -> str:
        ad = self.config.agir_model if agirlik == AGIR else self.config.hafif_model
        if not ad:
            raise ModelError(
                f"'{agirlik}' ağırlığı için model tanımlı değil — "
                "/model komutuyla seçebilirsiniz."
            )
        return ad

    @guarded("Model Listesi", ModelError)
    def list_available(self) -> List[str]:
        """Motorda GERÇEKTEN kurulu modeller. Kaynak config değil motordur."""
        return self.saglayici.modeller()

    # ------------------------------------------------------------------ #

    @guarded("Model İsteği", ModelError)
    def send(
        self,
        messages: List[dict],
        on_token: Optional[TokenCallback] = None,
        agirlik: str = HAFIF,
    ) -> str:
        """
        Sohbet Modu (Bölüm 11.1). Geçmişi taşır, serbest metin döner.
        on_token verilirse ve akış açıksa cevap parça parça iletilir;
        dönen değer her hâlükârda TAM metindir — sözleşme değişmez.
        """
        return self._cagir(
            self.saglayici.sohbet,
            agirlik,
            messages=messages,
            model=self.model_for(agirlik),
            stream=self.config.stream,
            on_token=on_token,
        )

    def _cagir(self, islev, agirlik: str, *args, **kwargs):
        """
        Sağlayıcıyı çağırır ve destekliyorsa zaman aşımını geçirir.

        `zaman_asimi` sözleşmeye sonradan eklendi. Eski imzayla yazılmış
        bir motor (kendi motorunu yazan biri) bozulmasın diye imza
        kontrol edilir — "motor değişebilir" vaadi geriye doğru da
        geçerli olmalı.
        """
        import inspect

        try:
            destekliyor = "zaman_asimi" in inspect.signature(islev).parameters
        except (TypeError, ValueError):  # pragma: no cover
            destekliyor = False
        if destekliyor:
            kwargs["zaman_asimi"] = self._zaman_asimi(agirlik)
        return islev(*args, **kwargs)

    def _zaman_asimi(self, agirlik: str) -> int:
        """
        Ağır model çok daha yavaştır: Node yazarken 120 saniye yetmiyor.
        Sohbeti 10 dakika bekletmemek için ikisi ayrı tutulur.
        """
        if agirlik == AGIR:
            return max(self.config.agir_timeout, self.config.timeout)
        return self.config.timeout

    @guarded("Görsel İsteği", ModelError)
    def gorsel_sor(self, prompt: str, resimler, agirlik: str = HAFIF) -> str:
        """Görselli soru. Sağlayıcı desteklemiyorsa anlaşılır hata verir."""
        islev = getattr(self.saglayici, "gorsel_sor", None)
        if not callable(islev):
            raise ModelError(
                "Bu motor görsel desteklemiyor (sağlayıcıda gorsel_sor yok)."
            )
        return islev(
            prompt,
            self.model_for(agirlik),
            list(resimler or []),
            zaman_asimi=self._zaman_asimi(agirlik),
        )

    @guarded("Karar İsteği", ModelError)
    def decide(self, prompt: str, agirlik: str = HAFIF) -> str:
        """
        Karar Modu (Bölüm 11.1). Konuşma geçmişinden bağımsız, JSON
        isteyen, kullanıcıya asla gösterilmeyen çağrı. Dispatcher bunu
        kullanacak — bugün çağıran yoktur.

        Sohbet Modu ile aynı çağrıda BİRLEŞTİRİLMEZ (Bölüm 11.2).
        """
        return self._cagir(self.saglayici.karar, agirlik, prompt, self.model_for(agirlik))
