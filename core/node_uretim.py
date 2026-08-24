"""
Node Üretim Hattı
------------------
"/node yaz" isteğini alıp çalıştığı doğrulanmış bir Node'a dönüştüren
süreç. Denetim raporundaki S-01..S-09 bulguları burada kapatılır.

NEDEN DURUM MAKİNESİ
---------------------
İki ön yüz var: terminal ve tarayıcı. Süreç `input()` çağırsaydı
tarayıcıda çalışmazdı. Bu yüzden hat soru SORMAZ, "şu cevaplara
ihtiyacım var" der; cevabı kim toplarsa toplasın.

    hat.basla(istek)     -> Durum(asama=SORULAR, sorular=[...])
    hat.cevapla({...})   -> Durum(asama=ONAY, ozet, maliyet)
    hat.onayla([...])    -> Durum(asama=BITTI, sonuclar=[...])

AŞAMALAR
--------
    1. Geçmiş kontrolü      S-04: "tekrar edecek mi" beyana değil,
                            hafızadaki kanıta dayansın.
    2. Çözümleme            Kaç iş? Her iş için VAR / YETERSİZ / YOK
                            (S-07: kısmi örtüşme).
    3. Sorular tek pakette  S-03: kullanıcı üç kez bölünmesin.
    4. Onay + maliyet       S-09: kaç ağır çağrı, ne kadar sürer,
                            "hepsi mi sadece şu mu".
    5. Üretim döngüsü       Her iş için:
         a. tasarla         (ağır model)
         b. yetenek         S-01: bağımlılık YAZIMDAN ÖNCE kontrol
         c. kur + denetle   statik, kod çalıştırılmadan
         d. dene            ayrı süreç, zaman aşımlı, kademeli
         e. başarısızsa     S-02: en fazla 2 yeniden deneme, HER
                            DENEMEDE FARKLI DEĞİŞKEN değişir
    6. Teslim               S-08: yaşam sonu (`/node kaldir`) hatırlatılır
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from . import yetenek as yetenek_modulu
from .node_deneme import DenemeRaporu, NodeDenemesi

logger = logging.getLogger("govde")

SORULAR = "sorular"
ONAY = "onay"
BITTI = "bitti"
IPTAL = "iptal"

VAR = "var"
YETERSIZ = "yetersiz"
YOK = "yok"

AZAMI_DENEME = 3          # 1 ilk deneme + 2 yeniden deneme (S-02)

# Canlı kullanımda "bilgisayarı kontrol eden bir sistem" isteği 15 ayrı
# Node'a bölündü ve hiçbiri durdurmadı. Bu kadar çok parça isteyen bir
# istek, aslında tek tek Node değil BİR SİSTEM istiyordur.
AZAMI_IS = 5

# Arama eşiği: bu sayıda ya da daha az Node ile çözülebilen bir istek
# için internete çıkmaya değmez. "Satır say", "iki sayıyı çarp" gibi
# işler için hazır çözüm aramak yalnızca yavaşlatır.
ARAMA_ESIGI = 2
AGIR_CAGRI_SANIYE = 45    # kaba tahmin, maliyet göstermek için


# --------------------------------------------------------------------- #
# Veri yapıları
# --------------------------------------------------------------------- #


@dataclass
class Soru:
    anahtar: str
    metin: str
    secenekler: List[str] = field(default_factory=list)
    zorunlu: bool = True
    aciklama: str = ""


@dataclass
class Is:
    ad: str = ""
    # Kullanıcı organ/node/plugin ayrımını bilmek zorunda değil:
    # "şunu yapan bir şey yaz" der, türü sistem belirler.
    parca_turu: str = "node"     # node | organ | plugin
    tur_gerekce: str = ""
    aciklama: str = ""
    durum: str = YOK           # var | yetersiz | yok
    mevcut: str = ""           # ilgili Node'un adı (var/yetersiz ise)
    eksik: str = ""            # yetersizse neyin eksik olduğu

    @property
    def yazilacak(self) -> bool:
        return self.durum != VAR


@dataclass
class UretimSonucu:
    ad: str = ""
    parca_turu: str = "node"
    hedef_klasor: str = ""
    basarili: bool = False
    yol: Optional[str] = None
    mesaj: str = ""
    deneme_sayisi: int = 0
    deneme_raporu: Optional[DenemeRaporu] = None
    sorunlar: List[str] = field(default_factory=list)


@dataclass
class Durum:
    asama: str
    sorular: List[Soru] = field(default_factory=list)
    isler: List[Is] = field(default_factory=list)
    mesaj: str = ""
    maliyet: str = ""
    sonuclar: List[UretimSonucu] = field(default_factory=list)
    gecmis_kaniti: str = ""
    kapsam_uyarisi: str = ""


# --------------------------------------------------------------------- #


class UretimHatti:
    def __init__(
        self,
        node_yazar,
        node_defteri,
        deneme: NodeDenemesi,
        model_client,
        hafiza=None,
        arastirmaci=None,
        proje_kok=None,
    ):
        self.yazar = node_yazar
        self.defter = node_defteri
        self.deneme = deneme
        self.model_client = model_client
        self.hafiza = hafiza
        # Hazır çözüm araştırması: var olan olgun bir aracı sarmalamak,
        # sıfırdan yazmaktan neredeyse her zaman iyidir.
        self.arastirmaci = arastirmaci
        from pathlib import Path as _Path

        self.proje_kok = _Path(proje_kok) if proje_kok else _Path(".")
        self.son_arastirma = None
        self.kapsam_uyarisi = ""

        self.istek: str = ""
        self.isler: List[Is] = []
        self.cevaplar: Dict[str, str] = {}
        self.gecmis_kaniti: str = ""

    # ------------------------------------------------------------------ #
    # 1-3. Başla: geçmiş, çözümleme, sorular
    # ------------------------------------------------------------------ #

    def basla(self, istek: str) -> Durum:
        self.istek = istek.strip()
        self.cevaplar = {}
        if not self.istek:
            return Durum(asama=IPTAL, mesaj="boş istek")

        self.gecmis_kaniti = self._gecmiste_ara(self.istek)
        cozumleme = self._cozumle(self.istek)
        cozumleme = self._kapsami_denetle(cozumleme)
        if cozumleme is None:
            # Çözümleme yapılamadıysa tek iş varsayıp devam et; kullanıcıyı
            # çıkmaza sokma.
            self.isler = [Is(ad="", aciklama=self.istek, durum=YOK)]
        else:
            self.isler = cozumleme

        # Yazılacak bir şey yoksa kullanıcıyı "Yaz" düğmesiyle
        # oyalama: durumu hemen söyle.
        if self.isler and not any(i.yazilacak for i in self.isler):
            varlar = ", ".join(i.mevcut or i.ad for i in self.isler)
            return Durum(
                asama=IPTAL,
                isler=self.isler,
                mesaj=(
                    f"Bu iş için zaten bir şey var: {varlar}. "
                    "Yeni bir şey yazmaya gerek yok — doğrudan "
                    "kullanabilirsiniz."
                ),
            )

        return Durum(
            asama=SORULAR,
            isler=self.isler,
            kapsam_uyarisi=self.kapsam_uyarisi,
            sorular=self._sorulari_hazirla(),
            gecmis_kaniti=self.gecmis_kaniti,
        )

    def _gecmiste_ara(self, istek: str) -> str:
        """
        S-04: "tekrar edecek mi" sorusunun cevabı beyan değil kanıt olmalı.
        Kullanıcı o an hevesli olduğu için neredeyse her zaman "evet" der.
        Hafızada benzer bir istek varsa bu gerçek bir tekrar sinyalidir.
        """
        if self.hafiza is None:
            return ""
        kelimeler = {k for k in re.split(r"\W+", istek.lower()) if len(k) > 3}
        if not kelimeler:
            return ""
        try:
            projeler = self.hafiza.read_index()
        except Exception:  # noqa: BLE001
            return ""

        en_iyi, en_iyi_skor = "", 0
        for ad, aciklama in projeler.items():
            havuz = {
                k for k in re.split(r"\W+", f"{ad} {aciklama}".lower()) if len(k) > 3
            }
            skor = len(kelimeler & havuz)
            if skor > en_iyi_skor:
                en_iyi, en_iyi_skor = ad, skor
        if en_iyi_skor >= 2:
            return f"'{en_iyi}' projesinde benzer bir iş geçmişte yapılmış"
        return ""

    def _cozumle(self, istek: str) -> Optional[List[Is]]:
        mevcutlar = self._mevcut_ozet()
        prompt = _COZUMLEME_PROMPT.format(istek=istek, mevcutlar=mevcutlar)
        try:
            # Çözümleme hafif modelle yapılır: "bu kaç iş?" sorusu kod
            # yazmak kadar zor değil ve her /node yaz komutunda çalışıyor.
            # Ağır modele sormak her isteğe 10-20 saniye ekliyordu.
            ham = self.model_client.decide(prompt, agirlik="hafif")
        except Exception as exc:  # noqa: BLE001
            logger.warning("Çözümleme yapılamadı: %s", exc)
            return None

        from .node_yazar import _json_ayikla

        veri = _json_ayikla(ham)
        if not isinstance(veri, dict) or not isinstance(veri.get("isler"), list):
            return None

        kayitli = {n.ad for n in self.defter.nodelar}
        isler: List[Is] = []
        for madde in veri["isler"]:
            if not isinstance(madde, dict):
                continue
            mevcut = str(madde.get("mevcut") or "").strip()
            durum = str(madde.get("durum") or "").strip().lower()
            # Model olmayan bir Node'u "var" diye gösterebilir.
            if mevcut and mevcut not in kayitli:
                mevcut, durum = "", YOK
            if durum not in (VAR, YETERSIZ, YOK):
                durum = VAR if mevcut else YOK
            if durum in (VAR, YETERSIZ) and not mevcut:
                durum = YOK
            ham_ad = str(madde.get("ad", "")).strip()
            ham_aciklama = str(madde.get("aciklama", "")).strip()
            isler.append(
                Is(
                    parca_turu=_parca_turu_coz(madde.get("parca_turu")),
                    tur_gerekce=str(madde.get("tur_gerekce", "")).strip(),
                    ad=ham_ad or _addan_uret(ham_aciklama),
                    aciklama=str(madde.get("aciklama", "")).strip(),
                    durum=durum,
                    mevcut=mevcut,
                    eksik=str(madde.get("eksik", "")).strip(),
                )
            )
        isler = [i for i in isler if i.ad or i.aciklama]
        return isler or None

    def _kapsami_denetle(self, isler):
        """
        Çok parçaya bölünen bir istek yanlış türde çözümlenmiştir.

        Kullanıcı "bilgisayarı kontrol eden bir sistem" istediğinde
        15 ayrı Node üretmek, isteği anlamamak demektir: o bir
        SİSTEMDİR — plugin ya da organ. Bu sınır aşıldığında yeniden
        değerlendirilir; model ısrar ederse kullanıcıya sorulur.
        """
        if not isler or len(isler) <= AZAMI_IS:
            return isler

        yazilacak = [i for i in isler if i.yazilacak]
        if len(yazilacak) <= AZAMI_IS:
            return isler

        logger.info(
            "%d iş çıktı (sınır %d) — kapsam yeniden değerlendiriliyor",
            len(yazilacak),
            AZAMI_IS,
        )
        yeniden = self._butun_olarak_coz(len(yazilacak))
        if yeniden:
            return yeniden

        # Model ısrar ediyorsa kullanıcıya bırakılır ama uyarı taşınır.
        self.kapsam_uyarisi = (
            f"Bu istek {len(yazilacak)} ayrı parçaya bölündü. Bu kadar çok "
            "parça genelde tek tek Node değil, bir SİSTEM (plugin ya da "
            "organ) istendiğinin işaretidir. İsteği daha dar tarif etmeyi "
            "ya da tek bir plugin olarak yazdırmayı düşünün."
        )
        return isler

    def _butun_olarak_coz(self, parca_sayisi: int):
        """İsteği bir bütün olarak, tek parça halinde çözmeyi dener."""
        prompt = _BUTUN_PROMPT.format(sayi=parca_sayisi, istek=self.istek)

        try:
            from .yardimci import json_ayikla

            veri = json_ayikla(self.model_client.decide(prompt, agirlik="hafif"))
        except Exception as exc:  # noqa: BLE001
            logger.warning("Kapsam yeniden değerlendirilemedi: %s", exc)
            return None

        if not isinstance(veri, dict) or veri.get("bolunemez"):
            return None
        ad = str(veri.get("ad", "")).strip()
        if not ad:
            return None

        logger.info("Kapsam düzeltildi: tek %s olarak yazılacak",
                    veri.get("parca_turu"))
        return [
            Is(
                ad=ad,
                aciklama=str(veri.get("aciklama", "")).strip(),
                parca_turu=_parca_turu_coz(veri.get("parca_turu")),
                tur_gerekce=str(veri.get("tur_gerekce", "")).strip(),
                durum=YOK,
            )
        ]

    def _mevcut_ozet(self) -> str:
        satirlar = [
            f"- {n.ad}: {n.tetik_ifadesi}" for n in self.defter.nodelar
        ]
        return "\n".join(satirlar) if satirlar else "(hiç Node yok)"

    def _sorulari_hazirla(self) -> List[Soru]:
        """S-03: bütün sorular tek pakette, yazım başlamadan önce."""
        sorular: List[Soru] = []

        # "Bu iş tekrar edecek mi?" sorusu kaldırıldı: kullanıcı zaten
        # `/node yaz` yazmışsa istediği bellidir. Soru her seferinde
        # "evet" cevabını alıyordu, yani karar üretmiyordu.

        for is_ in self.isler:
            if is_.durum == YETERSIZ:
                sorular.append(
                    Soru(
                        anahtar=f"yetersiz:{is_.ad}",
                        metin=(
                            f"'{is_.mevcut}' bu işi kısmen karşılıyor"
                            + (f" ({is_.eksik} eksik)" if is_.eksik else "")
                            + ". Ne yapayım?"
                        ),
                        secenekler=["yeni node yaz", "mevcudu kullan"],
                        aciklama=(
                            "Mevcut Node'u değiştirmek onu kullanan başka "
                            "şeyleri de etkiler; yeni yazmak iki benzer Node "
                            "bırakır."
                        ),
                    )
                )

        # "Örnek girdi verir misiniz?" sorusu kaldırıldı: kullanıcıya
        # iş yaptırmak yerine örneği model üretir. Node'un tasarımı
        # zaten elimizde — parametrelerine bakıp makul bir örnek
        # uydurmak modelin işi.
        return sorular

    # ------------------------------------------------------------------ #
    # 4. Cevaplar -> onay
    # ------------------------------------------------------------------ #

    def cevapla(self, cevaplar: Dict[str, str]) -> Durum:
        self.cevaplar = {k: str(v).strip() for k, v in (cevaplar or {}).items()}

        if self.cevaplar.get("tekrar", "").lower() in ("hayır", "hayir", "h", "no"):
            return Durum(
                asama=IPTAL,
                mesaj=(
                    "Tek seferlik iş için Node yazılmadı. Bu işi doğrudan "
                    "sohbette isteyebilirsiniz."
                ),
            )

        for is_ in self.isler:
            secim = self.cevaplar.get(f"yetersiz:{is_.ad}", "")
            if secim.startswith("mevcud"):
                is_.durum = VAR

        yazilacaklar = [i for i in self.isler if i.yazilacak]
        if not yazilacaklar:
            return Durum(
                asama=IPTAL,
                isler=self.isler,
                mesaj=(
                    "Yazılacak yeni Node yok — hepsi zaten var. Dispatcher "
                    "bunları gerektiğinde kendisi sıraya koyar."
                ),
            )

        return Durum(
            asama=ONAY,
            isler=self.isler,
            maliyet=self._maliyet(len(yazilacaklar)),
            mesaj="Yazılacaklar: " + ", ".join(i.ad or "(isimsiz)" for i in yazilacaklar),
        )

    @staticmethod
    def _maliyet(adet: int) -> str:
        """S-09: kullanıcı ne kadar bekleyeceğini bilsin."""
        en_az = adet
        en_cok = adet * AZAMI_DENEME
        alt = max(1, en_az * AGIR_CAGRI_SANIYE // 60)
        ust = max(alt + 1, en_cok * AGIR_CAGRI_SANIYE // 60 + 1)
        return (
            f"{adet} Node için {en_az}-{en_cok} ağır model çağrısı "
            f"(kabaca {alt}-{ust} dakika). Yalnızca birini yazdırmak "
            "istersen adını söyleyebilirsin."
        )

    # ------------------------------------------------------------------ #
    # 5. Üretim
    # ------------------------------------------------------------------ #

    def aramaya_deger_mi(self) -> bool:
        """
        Küçük işler için internete çıkmaya değmez.

        Ölçüt: "bu iş ARAMA_ESIGI kadar Node ile çözülebiliyor mu?"
        Çözülebiliyorsa aramak yalnızca yavaşlatır — kelime sayan bir
        Node için GitHub taramak anlamsızdır.
        """
        yazilacak = [i for i in self.isler if i.yazilacak]
        if len(yazilacak) > ARAMA_ESIGI:
            return True
        # Tür node değilse (organ/plugin) iş büyüktür, aramaya değer.
        return any(i.parca_turu != "node" for i in yazilacak)

    def arastir(self, derin: bool = False):
        """
        Yazmadan ÖNCE hazır çözüm arar. Bulursa kullanıcıya gösterir;
        kullanıcı "bunu kullan" derse Node o aracı SARMALAR, sıfırdan
        yazmaz.

        Araştırma başarısız olursa üretim durmaz — arama bir kolaylık,
        ön koşul değil.
        """
        if self.arastirmaci is None:
            return None
        # Hepsi zaten varsa yazılacak bir şey yok; aramak anlamsız.
        if not any(i.yazilacak for i in self.isler):
            logger.info("Yazılacak iş yok — arama atlandı.")
            return None
        if not derin and not self.aramaya_deger_mi():
            logger.info("İş küçük — hazır çözüm araması atlandı.")
            return None
        try:
            self.son_arastirma = self.arastirmaci.arastir(self.istek, derin=derin)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Araştırma yapılamadı: %s", exc)
            self.son_arastirma = None
        self.kapsam_uyarisi = ""
        return self.son_arastirma

    def onayla(self, secilenler: Optional[List[str]] = None) -> Durum:
        yazilacaklar = [i for i in self.isler if i.yazilacak]
        if secilenler:
            yazilacaklar = [i for i in yazilacaklar if i.ad in secilenler]
        if not yazilacaklar:
            return Durum(asama=IPTAL, mesaj="seçilen iş yok")

        ornek = self.cevaplar.get("ornek", "")
        sonuclar = [self._tek_node_uret(is_, ornek) for is_ in yazilacaklar]
        return Durum(asama=BITTI, isler=self.isler, sonuclar=sonuclar)

    def _tek_node_uret(self, is_: Is, ornek: str) -> UretimSonucu:
        sonuc = UretimSonucu(ad=is_.ad)
        temel_istek = f"{is_.ad}: {is_.aciklama}" if is_.aciklama else is_.ad
        ek_yonerge = ""
        # Başarısız denemelerin dosyaları diskte birikiyordu: üç deneme
        # üç dosya bırakıyor, hepsi bir sonraki açılışta yükleniyordu.
        # Yalnızca SON deneme kalır.
        onceki_dosya = None
        onceki_dosya: Optional[Path] = None

        for deneme_no in range(1, AZAMI_DENEME + 1):
            sonuc.deneme_sayisi = deneme_no

            try:
                tasarim, ham = self.yazar.tasarim_iste(temel_istek, ek_yonerge)
            except Exception as exc:  # noqa: BLE001
                # Model zaman aşımı/bağlantı hatası tüm programı
                # düşürüyordu ve oturum kaydedilemeden kapanıyordu.
                # Bir Node yazılamaması, gövdenin ölmesi demek değildir.
                logger.warning("Tasarım istenemedi (deneme %d): %s", deneme_no, exc)
                sonuc.sorunlar.append(f"model yanıt vermedi: {exc}")
                ek_yonerge = (
                    "Önceki deneme model hatasıyla kesildi. DAHA KISA ve "
                    "daha basit bir tasarım üret."
                )
                if deneme_no == AZAMI_DENEME:
                    sonuc.mesaj = (
                        "Model yanıt vermedi (zaman aşımı olabilir). "
                        "config.yaml -> model.timeout değerini yükseltmeyi "
                        "ya da daha küçük bir ağır model seçmeyi deneyin."
                    )
                    return sonuc
                continue

            # --- S-01: bağımlılık, YAZIMDAN ÖNCE ---
            if isinstance(tasarim, dict):
                rapor = yetenek_modulu.kontrol(tasarim.get("ek_importlar") or [])
                if not rapor.eksiksiz:
                    ek_yonerge = (
                        "Şu modüller bu makinede KURULU DEĞİL: "
                        + ", ".join(rapor.yok)
                        + ". Yalnızca standart kütüphaneyle çözülebilen bir "
                        "yol seç ya da kurulu bir alternatif kullan."
                    )
                    sonuc.sorunlar.append(
                        "eksik bağımlılık: " + ", ".join(rapor.yok)
                    )
                    if deneme_no == AZAMI_DENEME:
                        sonuc.mesaj = (
                            "Gereken modüller kurulu değil: "
                            + rapor.kurulum_onerisi()
                        )
                        return sonuc
                    continue

            # Başarısız denemenin dosyası diskte kalırsa, sonraki deneme
            # KENDİ ADIYLA çakışır ve gerçek hata görünmez olur.
            self._basarisiz_dosyayi_sil(onceki_dosya)
            onceki_dosya = None

            yazim = self.yazar.dosyaya_kur(tasarim, ham)
            self._eski_denemeyi_sil(onceki_dosya, yazim.yol)
            onceki_dosya = yazim.yol
            sonuc.yol = str(yazim.yol) if yazim.yol else None
            onceki_dosya = yazim.yol

            if not yazim.gecerli:
                sonuc.sorunlar.extend(yazim.sorunlar)
                ek_yonerge = self._duzeltme_yonergesi(deneme_no, yazim.sorunlar)
                if deneme_no == AZAMI_DENEME:
                    # Son deneme: dosya incelenebilsin diye BIRAKILIR.
                    sonuc.mesaj = "Denetimden geçmedi: " + "; ".join(yazim.sorunlar[:3])
                    return sonuc
                continue

            # --- Deneme: ayrı süreç, zaman aşımlı ---
            ornek_p = self._ornek_parametreler(tasarim, ornek)
            if not ornek_p:
                ornek_p = self._ornek_uret(tasarim)
            deneme_raporu = self.deneme.dene(yazim.yol, ornek_p)
            sonuc.deneme_raporu = deneme_raporu

            if deneme_raporu.gecti:
                onceki_dosya = None  # kalsın
                sonuc.basarili = True
                sonuc.ad = yazim.ad or is_.ad
                # Tür kullanıcıya değil sisteme ait bir karardır; dosya
                # türüne göre doğru klasöre teslim edilir ve kullanıcıya
                # "organ klasörüne yazıldı" denebilir.
                sonuc.parca_turu = is_.parca_turu
                sonuc.hedef_klasor = self._teslim_et(yazim.yol, is_.parca_turu)
                sonuc.mesaj = (
                    "çalıştığı doğrulandı"
                    if ornek_p
                    else "sahte girdiyle çalıştı"
                )
                return sonuc

            hata = deneme_raporu.ilk_hata
            sonuc.sorunlar.append(f"{hata.ad}: {hata.mesaj}" if hata else "deneme başarısız")
            ek_yonerge = self._duzeltme_yonergesi(
                deneme_no, [hata.mesaj if hata else "deneme başarısız"]
            )

        sonuc.mesaj = (
            f"{AZAMI_DENEME} denemede de çalışan bir Node üretilemedi. "
            "Son deneme incelenmek üzere diskte bırakıldı."
        )
        return sonuc

    @staticmethod
    def _basarisiz_dosyayi_sil(yol: Optional[Path]) -> None:
        if yol is None:
            return
        try:
            Path(yol).unlink(missing_ok=True)
            Path(str(yol).replace(".py", ".rapor.md")).unlink(missing_ok=True)
        except OSError as exc:  # pragma: no cover
            logger.warning("Başarısız deneme dosyası silinemedi: %s", exc)

    def _teslim_et(self, yol, parca_turu: str) -> str:
        """
        Üretilen dosyayı TÜRÜNE göre doğru klasöre taşır ve klasör adını
        döner. Kullanıcıya "organ klasörüne yazıldı" diyebilmek için.

        Organ ve plugin klasörleri Node defteri tarafından taranmaz —
        onlar farklı sözleşmelere sahiptir ve kendi kayıt yolları vardır.
        """
        hedefler = {
            "organ": self.proje_kok / "organlar",
            "plugin": self.proje_kok / "pluginler",
        }
        hedef_dizin = hedefler.get(parca_turu)
        if hedef_dizin is None or yol is None:
            return "nodes"

        try:
            hedef_dizin.mkdir(parents=True, exist_ok=True)
            hedef = hedef_dizin / yol.name
            sayac = 2
            while hedef.exists():
                hedef = hedef_dizin / f"{yol.stem}_{sayac}{yol.suffix}"
                sayac += 1
            yol.replace(hedef)
            return hedef_dizin.name
        except OSError as exc:  # pragma: no cover
            logger.warning("Teslim edilemedi (%s): %s", parca_turu, exc)
            return "nodes"

    @staticmethod
    def _eski_denemeyi_sil(eski, yeni) -> None:
        """
        Bir önceki denemenin dosyasını siler. Model her denemede farklı
        bir ad seçebiliyor (sayi_topla → iki_sayiyi_topla), o yüzden
        yalnızca ad karşılaştırmak yetmiyor; yol karşılaştırılır.
        """
        if eski is None or eski == yeni:
            return
        try:
            eski.unlink(missing_ok=True)
            eski.with_suffix(".rapor.md").unlink(missing_ok=True)
            logger.info("Önceki deneme silindi: %s", eski.name)
        except OSError as exc:  # pragma: no cover
            logger.warning("Önceki deneme silinemedi (%s): %s", eski, exc)

    @staticmethod
    def _duzeltme_yonergesi(deneme_no: int, sorunlar: List[str]) -> str:
        """
        S-02: her yeniden denemede FARKLI bir değişken değişir.
        Aynı şeyi tekrar denemek, tanımsız bir döngünün ilk adımıdır.
        """
        ozet = "; ".join(sorunlar[:3])
        if deneme_no == 1:
            return (
                f"Önceki deneme şu sebeple başarısız oldu: {ozet}. "
                "Aynı yaklaşımı koru, yalnızca bu hatayı düzelt."
            )
        return (
            f"İkinci deneme de başarısız: {ozet}. "
            "Yaklaşımı DEĞİŞTİR: daha az adım, daha az bağımlılık, "
            "mümkünse yalnızca standart kütüphane kullanan daha basit bir "
            "çözüm üret."
        )

    def _ornek_uret(self, tasarim) -> Dict[str, str]:
        """
        Deneme girdisini model üretir. Kullanıcıya sormak yerine:
        tasarım elimizde, parametrelerine bakıp makul bir örnek
        uydurmak modelin işi.
        """
        params = (tasarim or {}).get("parametreler") or {}
        if not isinstance(params, dict) or not params:
            return {}

        try:
            from .yardimci import json_ayikla

            veri = json_ayikla(
                self.model_client.decide(
                    _ORNEK_PROMPT.format(
                        ad=tasarim.get("ad", ""),
                        aciklama=tasarim.get("aciklama", ""),
                        parametreler=json.dumps(params, ensure_ascii=False),
                    ),
                    agirlik="hafif",
                )
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Örnek girdi üretilemedi: %s", exc)
            veri = None

        if isinstance(veri, dict) and isinstance(veri.get("ornek"), dict):
            uretilen = {
                ad: str(d) for ad, d in veri["ornek"].items() if ad in params
            }
            if uretilen:
                return {ad: uretilen.get(ad, "deneme") for ad in params}
        return {ad: "deneme" for ad in params}

    @staticmethod
    def _ornek_parametreler(tasarim, ornek: str) -> Dict[str, str]:
        """Kullanıcının verdiği tek örneği ilk parametreye bağlar."""
        if not ornek or not isinstance(tasarim, dict):
            return {}
        params = tasarim.get("parametreler") or {}
        if not isinstance(params, dict) or not params:
            return {}
        ilk = list(params)[0]
        return {ad: (ornek if ad == ilk else "deneme") for ad in params}


PARCA_TURLERI = ("node", "organ", "plugin")


def _parca_turu_coz(deger) -> str:
    tur = str(deger or "").strip().lower()
    return tur if tur in PARCA_TURLERI else "node"


def _addan_uret(aciklama: str) -> str:
    """
    Model `ad` alanını boş bırakırsa açıklamadan bir ad türetir.
    Adsız iş, kullanıcıya "(isimsiz)" diye gösteriliyordu ve seçilemiyordu.
    """
    kelimeler = [
        k for k in re.split(r"\W+", (aciklama or "").lower(), flags=re.UNICODE) if k
    ][:3]
    ad = "_".join(kelimeler)
    return ad[:64] if ad else "yeni_node"


_COZUMLEME_PROMPT = """Bir kullanıcı isteğini, birbirinden bağımsız işlere ayır.

Kural: bir Node TEK bir iş yapar. Bir iş, tek başına istenebilen ve
gerekirse başka bir uygulamayla değiştirilebilen adımdır.

Ayırma ölçütü — her aday iş için sor:
  1. Bu adımı tek başına isteyebilir miyim?
  2. Bu adımı bir gün başka bir uygulamayla değiştirmek isteyebilir miyim?
İkisine de evet ise ayrı bir iştir.

ALT SINIR — çok küçük iş üretme: tek başına anlamsız bir adım kendi
işini oluşturmaz; onu en sıkı bağlı olduğu komşusuyla BİRLEŞTİR. Her iş
bir model çağrısı demektir; anlamsız kadar küçük işler maliyeti
gereksiz artırır.

PRATİK ÖLÇÜT: bir işi tarif ederken "bu TEK bir cümleyle
özetlenebilecek TEK bir sorumluluğa mı hizmet ediyor?" sorusuna hayır
diyorsan böl; evet diyorsan bölme.

Adlandırma: iş adı NE YAPTIĞINI söylesin, NEYLE yaptığını değil.
İyi: resim_metne, metin_ozetle. Kötü: tesseract_ocr, gpt_ozet.

Zaten var olan Node'lar:
{mevcutlar}

Her iş için "parca_turu" alanını doldur — kullanıcı bu ayrımı bilmez,
kararı SEN verirsin:

  "node"   Bir işi yapıp BİTİREN parça. Girdi alır, çıktı üretir.
           Örnek: dosya oku, metni özetle, resmi metne çevir.
  "organ"  Sürekli DİNLEYEN parça. Kimse istemeden sinyal üretir,
           bir turu kendisi başlatabilir.
           Örnek: mikrofon, ekran izleyici, dosya değişikliği izleyici.
  "plugin" Birden fazla node/organ'ı bir arada getiren, kendi
           ayarları ve arayüzü olan paket.
           Örnek: "ders notu asistanı" (OCR + özetleme + biçimlendirme).

Ölçüt: "kullanıcı bunu tek başına ister mi, yoksa arka planda hep mi
çalışır?" Tek başına isteniyorsa node; arka planda sürekliyse organ;
birkaç parçayı bir arada sunuyorsa plugin.

"tur_gerekce" alanına tek cümleyle NEDEN o türü seçtiğini yaz.

Her iş için "durum" alanını doldur:
  "var"      -> mevcut bir Node bu işi TAM olarak karşılıyor
  "yetersiz" -> mevcut bir Node yaklaşıyor ama yetmiyor ("eksik" alanına
                neyin eksik olduğunu yaz)
  "yok"      -> karşılayan bir Node yok

"var" ve "yetersiz" için "mevcut" alanına o Node'un adını yaz.

Kullanıcı isteği:
{istek}

Yalnızca şu biçimde JSON döndür, başka hiçbir şey yazma:
{{"isler": [{{"ad": "kisa_ad", "aciklama": "tek cümle ne yaptığı",
"parca_turu": "node", "tur_gerekce": "neden bu tür", "durum": "yok",
"mevcut": "", "eksik": ""}}], "gerekce": "kısa açıklama"}}"""


_BUTUN_PROMPT = """Bir kullanıcı isteği önce {sayi} ayrı parçaya bölündü.
Bu çok fazla — muhtemelen istek tek tek küçük araçlar değil, BİR SİSTEM
istiyor.

İsteği TEK bir parça olarak yeniden değerlendir:
  plugin  Birden fazla işi bir arada sunan paket. "Şunu yapan bir
          sistem/program istiyorum" biçimindeki isteklerin çoğu budur.
  organ   Arka planda sürekli dinleyen/izleyen parça.
  node    Tek bir işi yapıp biten parça.

Yalnızca gerçekten birbirinden bağımsız, ayrı ayrı istenecek işlerse
"bolunemez": true döndür.

İstek:
{istek}

Yalnızca şu biçimde JSON döndür, başka hiçbir şey yazma:
{{"bolunemez": false, "ad": "kisa_ad", "aciklama": "ne yapar",
"parca_turu": "plugin", "tur_gerekce": "neden bu tür"}}"""


_ORNEK_PROMPT = """Bir Node'un çalışıp çalışmadığını denemek için makul bir
örnek girdi üret.

Node: {ad}
Ne yapar: {aciklama}
Parametreler: {parametreler}

Örnek GERÇEKÇİ olsun — Node'un gerçekten işleyebileceği bir değer ver.
Dosya yolu isteniyorsa var olma ihtimali yüksek bir yol seç
(/tmp/deneme.txt gibi). Metin isteniyorsa birkaç kelimelik anlamlı bir
metin yaz.

Yalnızca şu biçimde JSON döndür:
{{"ornek": {{"parametre_adi": "değer"}}}}"""
