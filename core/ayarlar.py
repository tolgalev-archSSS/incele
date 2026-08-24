"""
Kullanıcı Ayarları — programın kendi yazdığı dosya
---------------------------------------------------
İki ayrı dosya vardır ve sahipleri farklıdır:

  config.yaml   -> İNSAN yazar. Açıklama satırları, varsayılanlar,
                   sistem ayarları. Program buraya ASLA yazmaz;
                   yazsaydı bütün yorum satırları silinirdi.

  ayarlar.yaml  -> PROGRAM yazar (/model, /organ komutları). Küçük,
                   yorumsuz, tek amaçlı. config.yaml'daki değerleri ezer.
                   Elle de düzenlenebilir.

Öncelik: ortam değişkeni > ayarlar.yaml > config.yaml > varsayılan.

Bu ayrım "iki gerçeklik kaynağı" değildir: config.yaml varsayılanı,
ayarlar.yaml kullanıcının seçimini tutar. Klasik varsayılan/override
düzenidir ve hangi dosyanın kim tarafından yazıldığı her zaman bellidir.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Dict

import yaml

logger = logging.getLogger("govde")


def node_adi_temizle(ad: str) -> str:
    return str(ad or "").strip()

BASLIK = (
    "# Bu dosyayı gövde kendisi yazar (/model ve /organ komutları).\n"
    "# Elle de düzenleyebilirsiniz. config.yaml'daki değerleri ezer.\n"
)


class Ayarlar:
    def __init__(self, path: Path):
        self.path = Path(path)

    def oku(self) -> Dict[str, Any]:
        if not self.path.exists():
            return {}
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                veri = yaml.safe_load(f) or {}
            return veri if isinstance(veri, dict) else {}
        except (OSError, yaml.YAMLError) as exc:
            # Ayar dosyası bozuksa gövde açılmalı — varsayılanlara düşülür.
            logger.warning("ayarlar.yaml okunamadı (%s), varsayılanlar kullanılıyor.", exc)
            return {}

    def yaz(self, veri: Dict[str, Any]) -> None:
        """Atomik yazma: yarım kalmış bir ayar dosyası bırakmaz."""
        metin = BASLIK + yaml.safe_dump(veri, allow_unicode=True, sort_keys=False)
        tmp = self.path.with_name(self.path.name + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(metin)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)
        logger.info("Ayarlar kaydedildi: %s", self.path)

    # ------------------------------------------------------------------ #

    def model_yaz(self, rol: str, ad: str) -> None:
        veri = self.oku()
        veri.setdefault("model", {})[rol] = ad
        self.yaz(veri)

    def menu_gizle(self, node_adi: str, gizli: bool) -> None:
        """
        Bir Node'u arayüz menüsünden gizler/gösterir.

        Node DOSYASINA dokunulmaz: kullanıcının arayüz tercihi ile
        Node'un kendi tanımı ayrı şeylerdir. Gizlenen Node kayıtlı
        kalır ve Dispatcher onu kullanmaya devam eder — yalnızca
        kullanıcı doğrudan tıklayamaz.
        """
        veri = self.oku()
        gizliler = set(veri.get("menu_gizli") or [])
        if gizli:
            gizliler.add(node_adi)
        else:
            gizliler.discard(node_adi)
        veri["menu_gizli"] = sorted(gizliler)
        self.yaz(veri)

    def plugin_gorunurluk(self, ad: str, arayuz: bool, ust_menu: bool) -> None:
        """
        Plugin iki yerde birden görünebilir: araç menüsünde düğme ve
        üst menüde kendi başlığı. Kullanıcı ikisini AYRI AYRI açar —
        sık kullandığını üst menüye alır, ara sıra kullandığını yalnızca
        araç menüsünde tutar.

        Plugin dosyasına dokunulmaz: bu kullanıcının tercihidir.
        """
        veri = self.oku()
        tablo = dict(veri.get("plugin_gorunurluk") or {})
        tablo[node_adi_temizle(ad)] = {
            "arayuz": bool(arayuz),
            "ust_menu": bool(ust_menu),
        }
        veri["plugin_gorunurluk"] = tablo
        self.yaz(veri)

    def organ_yaz(self, ad: str, acik: bool) -> None:
        veri = self.oku()
        veri.setdefault("organlar", {})[ad] = bool(acik)
        self.yaz(veri)
