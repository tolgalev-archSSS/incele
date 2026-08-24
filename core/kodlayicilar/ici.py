"""
İç kodlayıcı — kendi minimal uygulayıcımız.

Yaklaşım: modelden ARAMA/DEĞİŞTİRME blokları istenir, bloklar tam metin
eşleşmesiyle uygulanır. Eşleşme bulunamazsa hata modele geri beslenip
BİR KEZ daha denenir. O da olmazsa tam dosya moduna düşülür (yerel
modeller kısmi düzenlemede sık tıkanır; tam dosya daha yavaş ama daha
sağlam).

Bilinçli olarak yok: repo haritası, çok dosyalı otomatik keşif, lint,
test çalıştırma. Bunlar gerekirse `aider` kodlayıcısı devreye alınır —
karar geri dönülebilir olsun diye bu katman var.
"""

from __future__ import annotations

import logging
import re
from typing import List, Tuple

from ..node import NodeHatasi
from . import KodIstegi, KodSonucu

logger = logging.getLogger("govde")

ARA = "<<<<<<< ARA"
AYIR = "======="
DEGISTIR = ">>>>>>> DEGISTIR"

BLOK_DESENI = re.compile(
    r"^DOSYA:\s*(?P<dosya>.+?)\s*\n"
    + re.escape(ARA)
    + r"\s*\n(?P<ara>.*?)\n"
    + re.escape(AYIR)
    + r"\s*\n(?P<yeni>.*?)\n?"
    + re.escape(DEGISTIR),
    re.S | re.M,
)


class IciKodlayici:
    ad = "ici"

    def duzenle(self, istek: KodIstegi) -> KodSonucu:
        alan = istek.alan
        icerikler = {yol: alan.oku(yol) for yol in istek.dosyalar}

        prompt = self._blok_prompt(istek.istek, icerikler)
        for deneme in (1, 2):
            ham = istek.modele_sor(prompt)
            bloklar = self._bloklari_ayikla(ham)
            if not bloklar:
                prompt = self._hata_prompt(istek.istek, icerikler, "Hiç geçerli blok yok.")
                continue

            uygulandi, hata = self._uygula(alan, icerikler, bloklar)
            if hata is None:
                return KodSonucu(
                    degisen=sorted(uygulandi),
                    ozet=f"{len(bloklar)} değişiklik uygulandı ({len(uygulandi)} dosya).",
                )
            logger.warning("Blok uygulanamadı (deneme %d): %s", deneme, hata)
            prompt = self._hata_prompt(istek.istek, icerikler, hata)

        # Son çare: tam dosya. Yalnızca tek dosyalık işlerde anlamlı.
        if len(icerikler) == 1:
            return self._tam_dosya(istek, icerikler)

        raise NodeHatasi(
            "Model uygulanabilir bir değişiklik üretemedi. Tek dosyayla "
            "deneyin ya da config.yaml -> kod.kodlayici: aider yapın."
        )

    # ------------------------------------------------------------------ #

    @staticmethod
    def _dosya_bloklari(icerikler: dict) -> str:
        parcalar = []
        for yol, icerik in icerikler.items():
            parcalar.append(f"DOSYA: {yol}\n```\n{icerik}\n```")
        return "\n\n".join(parcalar)

    def _blok_prompt(self, istek: str, icerikler: dict) -> str:
        return (
            "Sen bir kod düzenleyicisin. Aşağıdaki isteği, verilen dosyalarda "
            "değişiklik yaparak yerine getir.\n\n"
            f"İSTEK:\n{istek}\n\n"
            f"DOSYALAR:\n{self._dosya_bloklari(icerikler)}\n\n"
            "Yanıtını YALNIZCA aşağıdaki biçimde ver. Açıklama yazma.\n"
            "Değiştirilecek her yer için bir blok:\n\n"
            f"DOSYA: <dosya yolu>\n{ARA}\n"
            "<değiştirilecek metnin BİREBİR kopyası>\n"
            f"{AYIR}\n<yeni metin>\n{DEGISTIR}\n\n"
            "Kurallar:\n"
            "- ARA kısmı dosyadaki metinle harfi harfine aynı olmalı "
            "(boşluklar ve girintiler dahil).\n"
            "- ARA kısmı dosyada yalnızca BİR kez geçecek kadar uzun olmalı.\n"
            "- Yalnızca yukarıda verilen dosya yollarını kullan.\n"
        )

    def _hata_prompt(self, istek: str, icerikler: dict, hata: str) -> str:
        return (
            self._blok_prompt(istek, icerikler)
            + f"\nÖNCEKİ DENEME BAŞARISIZ OLDU: {hata}\n"
            "ARA kısmını dosyadan birebir kopyaladığından emin ol.\n"
        )

    @staticmethod
    def _bloklari_ayikla(ham: str) -> List[Tuple[str, str, str]]:
        if not ham:
            return []
        temiz = re.sub(r"^```[a-zA-Z]*$", "", ham, flags=re.M)
        return [
            (m.group("dosya").strip(), m.group("ara"), m.group("yeni"))
            for m in BLOK_DESENI.finditer(temiz)
        ]

    @staticmethod
    def _uygula(alan, icerikler: dict, bloklar) -> Tuple[set, str]:
        """Hepsi ya uygulanır ya hiçbiri: önce bellekte dener, sonra yazar."""
        taslak = dict(icerikler)
        for dosya, ara, yeni in bloklar:
            if dosya not in taslak:
                return set(), f"'{dosya}' verilen dosyalar arasında değil."
            if not ara.strip():
                return set(), "ARA kısmı boş."
            sayi = taslak[dosya].count(ara)
            if sayi == 0:
                return set(), f"'{dosya}' içinde ARA metni bulunamadı."
            if sayi > 1:
                return set(), (
                    f"'{dosya}' içinde ARA metni {sayi} kez geçiyor; "
                    "daha uzun ve benzersiz bir parça seç."
                )
            taslak[dosya] = taslak[dosya].replace(ara, yeni, 1)

        degisen = {d for d in taslak if taslak[d] != icerikler[d]}
        for dosya in degisen:
            alan.yaz(dosya, taslak[dosya])
        return degisen, None

    def _tam_dosya(self, istek: KodIstegi, icerikler: dict) -> KodSonucu:
        (yol, icerik), = icerikler.items()
        logger.info("Blok modu başarısız, tam dosya moduna düşülüyor: %s", yol)
        ham = istek.modele_sor(
            "Aşağıdaki isteği uygula ve dosyanın YENİ TAM HALİNİ yaz.\n"
            "Yalnızca dosya içeriğini ver; açıklama, başlık, kod bloğu "
            "işareti yazma.\n\n"
            f"İSTEK:\n{istek.istek}\n\nDOSYA: {yol}\n```\n{icerik}\n```"
        )
        yeni = re.sub(r"^```[a-zA-Z]*\n|\n```$", "", (ham or "").strip())
        if not yeni.strip():
            raise NodeHatasi("Model boş dosya döndürdü, değişiklik yapılmadı.")
        if yeni.strip() == icerik.strip():
            return KodSonucu(degisen=[], ozet="Model değişiklik gerekmediğini söyledi.")
        istek.alan.yaz(yol, yeni if yeni.endswith("\n") else yeni + "\n")
        return KodSonucu(degisen=[yol], ozet="Tam dosya modunda yazıldı.")
