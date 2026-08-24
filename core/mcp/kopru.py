"""
MCP → Node köprüsü
------------------
Senin Node sözleşmesi bir MCP araç şemasının neredeyse aynısıdır:

    ad          <-> name
    aciklama    <-> description
    parametreler<-> inputSchema.properties

Bu yüzden MCP araçları otomatik olarak Node'a çevrilebilir. Dosya
sistemi, git, tarayıcı, veritabanı Node'larını elden yazmak gerekmez.

MCP'NİN GETİRMEDİĞİ İKİ ŞEY — ve nasıl doldurulduğu:

  agirlik   MCP'de yok. Sunucu bazında config'den gelir
            (mcp.sunucular.<ad>.agirlik). Varsayılan 'hafif'.

  gerekce   MCP'de yok. Otomatik olarak "MCP sunucusundan geldi: <ad>"
            yazılır. Bu somut bir ifadedir (nereden geldiğini söyler),
            dolayısıyla 15.3'ün soyut-gerekçe yasağını ihlal etmez —
            ama /node listesinde ithal Node'lar AYRI işaretlenir:
            elle yazılmış Node ile ithal Node aynı şey değildir.

  tetik_ifadesi  MCP'de yalnızca uzun description var. Kısa cümle
            description'ın ilk cümlesinden türetilir; yetmezse ağır
            modele bir kez sorulabilir (bkz. GOVDE.md).

YAZMA YETKİSİ: MCP sunucuları gövdenin `kod_alani` sınırını TANIMAZ,
kendi yetkileriyle çalışırlar. Bu yüzden yazma/silme yetkili araçlar
varsayılan olarak KİLİTLİDİR ve tek tek izin gerektirir. Sınıflandırma
sezgiseldir, dolayısıyla emin olunamayan araç yazma sayılır — yanılma
yönü güvenli tarafa doğrudur.
"""

from __future__ import annotations

import logging
import os
import re
from typing import Dict, List, Optional

from ..node import Node, NodeHatasi
from .istemci import McpArac, McpHatasi, McpSunucu

logger = logging.getLogger("govde")

# Sezgisel sınıflandırma. Araç adı köklere göre eşleştirilir; hem
# İngilizce (gerçek MCP sunucuları) hem Türkçe (kendi yazdığın sunucular)
# kökler tanınır.
#
# Eşleştirme kuralı: ad, harf olmayan her şeyden (alt çizgi dahil)
# parçalara ayrılır ve bir parça bir kökle TAM eşleşirse ya da kökten
# sonra en fazla 3 harf kalırsa (çoğul/çekim) sayılır. Böylece
# "get_settings" yazma sanılmaz ("settings" ≠ "set"), ama "delete_readme"
# de okuma sanılmaz — yazma kökleri ÖNCE bakılır.
YAZMA_KOKLERI = (
    "write", "create", "delete", "remove", "update", "insert", "put",
    "patch", "post", "push", "commit", "merge", "move", "rename", "copy",
    "execute", "exec", "run", "kill", "install", "publish", "send",
    "upload", "modify", "edit", "set", "drop", "truncate", "revoke",
    "yaz", "sil", "olustur", "guncelle", "degistir", "kaldir", "gonder",
    "calistir", "kur", "tasi", "kopyala", "ekle", "duzenle", "yukle",
)
OKUMA_KOKLERI = (
    "read", "get", "list", "search", "find", "query", "fetch", "show",
    "describe", "status", "diff", "log", "view", "count", "stat", "info",
    "oku", "listele", "ara", "getir", "goster", "bul", "durum", "bilgi",
    "incele", "sorgula", "say",
)

_KATLAMA = str.maketrans("ıİşŞğĞüÜöÖçÇ", "iisSgGuUoOcC")


def _parcalar(metin: str) -> List[str]:
    sade = (metin or "").lower().translate(_KATLAMA).lower()
    return [p for p in re.split(r"[^a-z0-9]+", sade) if p]


def _kok_tutuyor(parcalar: List[str], kokler) -> bool:
    for parca in parcalar:
        for kok in kokler:
            if parca == kok:
                return True
            if parca.startswith(kok) and len(parca) - len(kok) <= 3:
                return True
    return False


def yazma_araci_mi(arac: McpArac) -> bool:
    """
    Emin olunamıyorsa YAZMA sayılır. Yanılma yönü kasıtlı olarak güvenli
    tarafa doğrudur: fazladan izin sormak, sessizce silmekten iyidir.
    """
    # Şemada açık bir ipucu varsa ona güven.
    ipucu = (arac.sema or {}).get("annotations") or {}
    if isinstance(ipucu, dict):
        if ipucu.get("readOnlyHint") is True:
            return False
        if ipucu.get("destructiveHint") is True:
            return True

    ad_parcalari = _parcalar(arac.ad)
    # Yazma kökleri önce: "delete_readme" okuma sanılmasın.
    if _kok_tutuyor(ad_parcalari, YAZMA_KOKLERI):
        return True
    if _kok_tutuyor(ad_parcalari, OKUMA_KOKLERI):
        return False

    # Ad belirsizse açıklamaya bak.
    aciklama_parcalari = _parcalar(arac.aciklama)
    if _kok_tutuyor(aciklama_parcalari, YAZMA_KOKLERI):
        return True
    if _kok_tutuyor(aciklama_parcalari, OKUMA_KOKLERI):
        return False
    return True  # bilinmiyor -> güvenli taraf


def _kisa_cumle(metin: str, azami: int = 155) -> str:
    metin = " ".join((metin or "").split())
    if not metin:
        return ""
    ilk = re.split(r"(?<=[.!?])\s", metin)[0]
    if len(ilk) > azami:
        ilk = ilk[: azami - 1].rstrip() + "…"
    return ilk


def node_uret(arac: McpArac, sunucu: McpSunucu, agirlik: str = "hafif",
              izinli: bool = True) -> Node:
    """Bir MCP aracını Node'a çevirir. Dönen nesne normal bir Node'dur."""
    yazma = yazma_araci_mi(arac)
    tetik = _kisa_cumle(arac.aciklama) or f"{arac.ad} aracı gerektiğinde."

    class McpNode(Node):
        ad = arac.tam_ad
        tetik_ifadesi = tetik
        aciklama = arac.aciklama or f"MCP aracı: {arac.sunucu}/{arac.ad}"
        parametreler = arac.parametre_aciklamalari()
        gerekce = f"MCP sunucusundan geldi: {arac.sunucu}/{arac.ad}"

        # İthal Node'ları elle yazılanlardan ayırt etmek için:
        mcp = True
        mcp_sunucu = arac.sunucu
        mcp_arac = arac.ad
        yazma_yetkili = yazma
        izin_verildi = izinli

        def calistir(self, girdi, baglam) -> str:
            if self.yazma_yetkili and not self.izin_verildi:
                raise NodeHatasi(
                    f"'{self.ad}' yazma/silme yetkili bir MCP aracı ve izin "
                    f"verilmemiş. '/mcp izin {self.ad}' ile açabilirsiniz."
                )
            argumanlar = {
                ad: deger
                for ad, deger in (girdi.parametreler or {}).items()
                if deger not in (None, "")
            }
            try:
                return sunucu.cagir(arac.ad, argumanlar)
            except McpHatasi as hata:
                raise NodeHatasi(str(hata)) from hata

    McpNode.agirlik = "agir" if agirlik == "agir" else "hafif"
    McpNode.__name__ = f"Mcp_{arac.sunucu}_{arac.ad}"
    return McpNode()


def _ortam_hazirla(tanim: dict, sunucu_adi: str) -> Optional[dict]:
    """
    Sunucuya verilecek ortam değişkenlerini hazırlar.

    GİZLİ BİLGİ config.yaml'a YAZILMAZ. Değer "$AD" biçimindeyse gerçek
    ortamdan okunur:

        ortam:
          GITHUB_PERSONAL_ACCESS_TOKEN: "$GITHUB_TOKEN"

    Böylece token dosyada değil kabuk ortamında durur. Düz metin değer
    de kabul edilir (ayarlar.yaml gibi paylaşılmayan bir dosya için),
    ama önerilmez.
    """
    istenen = (tanim or {}).get("ortam") or {}
    if not isinstance(istenen, dict):
        raise McpHatasi(f"'{sunucu_adi}': 'ortam' bir sözlük olmalı.")
    if not istenen:
        return None  # ebeveyn ortamı miras alınır

    ortam = dict(os.environ)
    eksik = []
    for ad, deger in istenen.items():
        deger = str(deger)
        if deger.startswith("$"):
            gercek = os.environ.get(deger[1:])
            if not gercek:
                eksik.append(f"{ad} <- ${deger[1:]}")
                continue
            ortam[str(ad)] = gercek
        else:
            ortam[str(ad)] = deger
    if eksik:
        raise McpHatasi(
            f"'{sunucu_adi}' için ortam değişkeni tanımsız: {', '.join(eksik)}. "
            "Kabuğunuzda export edin."
        )
    return ortam


class McpKoprusu:
    """Açık MCP sunucularını bağlar ve araçlarını Node defterine ekler."""

    def __init__(self, tanimlar: Dict[str, dict], izinler: Optional[Dict[str, bool]] = None):
        self.tanimlar = tanimlar or {}
        self.izinler = izinler or {}
        self.sunucular: Dict[str, McpSunucu] = {}
        self.hatalar: List[tuple] = []
        self.araclar: List[Node] = []

    def bagla(self, defter) -> None:
        for ad, tanim in self.tanimlar.items():
            if not (tanim or {}).get("acik"):
                logger.info("MCP sunucusu kapalı, atlanıyor: %s", ad)
                continue
            komut = (tanim or {}).get("komut")
            if not komut:
                self.hatalar.append((ad, "'komut' tanımlı değil"))
                continue
            if isinstance(komut, str):
                komut = komut.split()

            try:
                ortam = _ortam_hazirla(tanim, ad)
            except McpHatasi as hata:
                self.hatalar.append((ad, str(hata)))
                logger.error("MCP sunucusu atlandı (%s): %s", ad, hata)
                continue

            sunucu = McpSunucu(
                ad=ad, komut=[str(p) for p in komut],
                ortam=ortam,
                dizin=(tanim.get("dizin") or None),
            )
            try:
                araclar = sunucu.araclar()
            except McpHatasi as hata:
                # Bir sunucunun patlaması gövdeyi düşürmez.
                self.hatalar.append((ad, str(hata)))
                logger.error("MCP sunucusu bağlanamadı (%s): %s", ad, hata)
                sunucu.durdur()
                continue

            self.sunucular[ad] = sunucu
            agirlik = str((tanim or {}).get("agirlik", "hafif")).lower()
            for arac in araclar:
                node = node_uret(
                    arac, sunucu, agirlik=agirlik,
                    izinli=bool(self.izinler.get(arac.tam_ad, False)),
                )
                if defter.kaydet(node, kaynak=f"mcp:{ad}"):
                    self.araclar.append(node)

    def durdur(self) -> None:
        for sunucu in self.sunucular.values():
            sunucu.durdur()
