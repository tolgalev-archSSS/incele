"""
Model Sağlayıcıları — "Motor değişebilir, sözleşme sabit kalır" (Bölüm 3)
--------------------------------------------------------------------------
Gövdenin modele açılan TEK kapısı `ModelClient`'tır. Kapının arkasında
hangi motorun durduğu gövdeyi ilgilendirmez. Bu paket o motorları
barındırır.

Yeni bir motor eklemek (Ollama ölürse, ya da daha iyisi çıkarsa):
  1. Bu klasöre yeni bir dosya: `Saglayici` sözleşmesini uygulayan sınıf.
  2. `KAYIT` sözlüğüne bir satır.
  3. config.yaml -> model.saglayici: "yeni_motor"

Gövdenin başka hiçbir yerine dokunulmaz. `ModelClient`, `Pipeline`,
`IOInterface`, hafıza — hepsi aynı kalır.
"""

from __future__ import annotations

from typing import Callable, Dict, List, Optional, Protocol

TokenCallback = Callable[[str], None]


class Saglayici(Protocol):
    """Bir model motorunun gövdeye vermesi gereken en küçük söz."""

    ad: str

    def saglik_kontrolu(self) -> None:
        """Erişilemiyorsa HealthCheckError fırlatır."""

    def modeller(self) -> List[str]:
        """Motorda gerçekten kurulu model adları."""

    def sohbet(
        self,
        messages: List[dict],
        model: str,
        stream: bool = False,
        on_token: Optional[TokenCallback] = None,
        zaman_asimi: Optional[int] = None,
    ) -> str:
        """
        Sohbet Modu (Bölüm 11.1): geçmişi taşır, serbest metin döner.
        `zaman_asimi` verilmezse sağlayıcı kendi varsayılanını kullanır.
        """

    def karar(
        self, prompt: str, model: str, zaman_asimi: Optional[int] = None
    ) -> str:
        """
        Karar Modu (Bölüm 11.1): konuşma geçmişinden bağımsız (stateless),
        yapılandırılmış çıktı (JSON) ister, kullanıcıya gösterilmez.
        Dispatcher bunu kullanacak; bugün çağıran yok.
        """


def olustur(config) -> Saglayici:
    """config.yaml'daki `model.saglayici` alanına göre motoru kurar."""
    from ..error_handling import ConfigError
    from .ollama import OllamaSaglayici

    KAYIT: Dict[str, type] = {
        "ollama": OllamaSaglayici,
    }

    ad = (getattr(config, "saglayici", "ollama") or "ollama").strip().lower()
    if ad not in KAYIT:
        raise ConfigError(
            f"Bilinmeyen model sağlayıcısı: '{ad}'. "
            f"Seçenekler: {', '.join(sorted(KAYIT))}"
        )
    return KAYIT[ad](config)
