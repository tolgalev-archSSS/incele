"""
Ortak Yardımcılar
------------------
Denetim bulgusu B-09: `_json_ayikla` iki ayrı dosyada, işlevsel olarak
aynı şekilde duruyordu. Biri düzeltilirse diğeri geride kalırdı — klasik
kayma. Tek nüshaya indirildi.

Buradaki fonksiyonların ortak özelliği: model çıktısını temizlemek.
Yerel modeller istenen biçimin etrafına açıklama, markdown bloğu ya da
başlık ekler. Bu tolerans, prompt'u sıkılaştırmanın yerine geçmez ama
sıkılaştırmanın tutmadığı yerde işi kurtarır.
"""

from __future__ import annotations

import json
import re
from typing import Any, Optional

_BLOK_DESENI = re.compile(r"^```(?:json|py|python)?|```$", re.M)
_KOD_BLOGU = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.S)


def json_ayikla(ham: str) -> Optional[Any]:
    """
    Model çıktısından ilk JSON nesnesini çıkarır.

    Üç kademe: doğrudan çözümle → markdown bloğunu soy → ilk `{` ile son
    `}` arasını kes. Hiçbiri tutmazsa None.
    """
    if not ham:
        return None

    aday = ham.strip()
    for deneme in (aday, _BLOK_DESENI.sub("", aday).strip()):
        if not deneme:
            continue
        try:
            return json.loads(deneme)
        except json.JSONDecodeError:
            pass

    temiz = _BLOK_DESENI.sub("", aday).strip()
    bas, son = temiz.find("{"), temiz.rfind("}")
    if bas != -1 and son > bas:
        try:
            return json.loads(temiz[bas : son + 1])
        except json.JSONDecodeError:
            return None
    return None


def kod_ayikla(ham: str) -> str:
    """Model kodu markdown bloğuna sarmış olabilir; içindekini döner."""
    if not ham:
        return ""
    ham = ham.strip()
    blok = _KOD_BLOGU.search(ham)
    return blok.group(1).strip() if blok else ham


def kirp(metin: str, tavan: int, not_metni: str = "kırpıldı") -> str:
    """
    Uzun metni tavana indirir ve kırpıldığını METNİN İÇİNDE belirtir.
    Sessiz kırpma, veri kaybını gizlemek demektir.
    """
    if metin is None:
        return ""
    if tavan <= 0 or len(metin) <= tavan:
        return metin
    return metin[:tavan] + (
        f"\n\n(...{not_metni}: {len(metin)} karakterin ilk {tavan} "
        "karakteri gösteriliyor...)"
    )


# --------------------------------------------------------------------- #
# Türkçe kelime eşleştirme
# --------------------------------------------------------------------- #
# Türkçe sondan eklemeli: "dosyasında", "dosyanın", "dosyayı" hep aynı
# kökten gelir ama tam kelime karşılaştırmasıyla hiçbiri eşleşmez. Canlı
# koşturmada "deneme.txt dosyasında ne yazıyor" cümlesi bu yüzden
# `dosya_oku` Node'unu bulamadı.
#
# Kaba ama ucuz çözüm: ilk KOK_UZUNLUK harfi. Morfolojik çözümleyici
# değil; isimlerde iyi çalışır ("dosya", "metin", "özetl"), ünlü düşmesi
# olan sözcüklerde ("resim/resmi") tutmaz. Sinyalin çoğu isimlerden
# geldiği için bu ölçüde yeterli.
KOK_UZUNLUK = 5
ASGARI_KELIME = 4


def kokler(metin: str) -> set:
    """Metni karşılaştırılabilir köklere indirir."""
    parcalar = re.split(r"[\W_]+", (metin or "").lower(), flags=re.UNICODE)
    return {p[:KOK_UZUNLUK] for p in parcalar if len(p) >= ASGARI_KELIME}


def ortusme_puani(istek: str, ad: str, aciklama: str = "") -> int:
    """
    İstek ile bir Node arasındaki benzerlik puanı.

    Node ADINDAKİ eşleşme 2 puan, açıklamadakiler 1 puan: adın ne
    yaptığını söylemesi kuralımız olduğu için ad daha güçlü sinyaldir.
    """
    istek_kokleri = kokler(istek)
    if not istek_kokleri:
        return 0
    puan = 2 * len(istek_kokleri & kokler(ad))
    puan += len(istek_kokleri & (kokler(aciklama) - kokler(ad)))
    return puan
