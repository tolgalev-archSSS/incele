"""
Yerel Arayüz Sunucusu
----------------------
Gövdenin İKİNCİ ön yüzü. Terminal (`io_interface`) kalır; bu onun
yerine geçmez, yanına gelir. Akış (`pipeline`), hafıza, Dispatcher ve
Node defteri hiç değişmez — mimarinin en baştan hazırlandığı durum bu.

Yeni bağımlılık YOK: Python'un kendi `http.server`'ı kullanılır.

GÜVENLİK
--------
- Sunucu yalnızca 127.0.0.1'e bağlanır, dışarıdan erişilemez.
- Her istek bir jeton ister. Jeton açılışta üretilir ve adres satırında
  verilir. Böylece makinede açık başka bir web sayfası bu sunucuya
  istek atamaz (yerel sunucular için klasik CSRF riski).

MENÜ
----
Menü elle yazılmaz, **defterden üretilir**. Ama her Node görünmez:
yalnızca `menu` alanı dolu olanlar. Bu bilinçli bir tercihtir — satır
sayan bir Node menüde yer kaplar, resim üreten bir Node yer hak eder.
"""

from __future__ import annotations

import json
import logging
import mimetypes
import secrets
import threading
from html import escape as kacisla_html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional
from urllib.parse import parse_qs, urlparse

from ..ayarlar import Ayarlar
from ..node import MOD, NodeBaglam, NodeGirdi, NodeHatasi
from ..parametre import menuleri_coz, sozluk_listesi
from ..plugin import PluginBaglam

logger = logging.getLogger("govde")

SAYFA_YOLU = Path(__file__).resolve().parent / "sayfa.html"
VARSAYILAN_MENU = "Araçlar"


class Arayuz:
    """Gövdeyi tarayıcıya açan ön yüz."""

    def __init__(
        self,
        pipeline,
        node_defteri,
        persistent_memory=None,
        config=None,
        node_paketleyici=None,
        yurutucu=None,
        olay_akisi=None,
        parca_defteri=None,
        uretim_hatti=None,
        komut_koprusu=None,
        host: str = "127.0.0.1",
        port: int = 8770,
    ):
        self.pipeline = pipeline
        self.defter = node_defteri
        self.hafiza = persistent_memory
        self.config = config
        self.paketleyici = node_paketleyici
        self.yurutucu = yurutucu
        self.olay_akisi = olay_akisi
        self.parca_defteri = parca_defteri
        self.uretim_hatti = uretim_hatti
        # Tarayıcı sohbetinde "/plugin", "/kabul" gibi komutları terminal
        # gibi çalıştırabilmek için (Bölüm 75) — verilmezse (örn. testte)
        # sohbet eskisi gibi doğrudan modele gider.
        self.komut_koprusu = komut_koprusu
        self._uretim_durumu = None
        self.host = host
        self.port = port
        self.jeton = secrets.token_urlsafe(16)
        self._sunucu: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        # Kendi kilidini tutmuyor: akışın kilidini paylaşıyor. Ayrı
        # kilitler, terminal ile tarayıcının birbirini görmemesi demekti.
        self._kilit = getattr(pipeline, "kilit", None) or threading.RLock()

    # ------------------------------------------------------------------ #
    # Yaşam döngüsü
    # ------------------------------------------------------------------ #

    @property
    def adres(self) -> str:
        return f"http://{self.host}:{self.port}/?jeton={self.jeton}"

    def baslat(self) -> str:
        if self._sunucu is not None:
            return self.adres

        arayuz = self

        class Islemci(_Islemci):
            pass

        Islemci.arayuz = arayuz

        for deneme in range(10):
            try:
                self._sunucu = ThreadingHTTPServer((self.host, self.port), Islemci)
                break
            except OSError:
                self.port += 1
        else:  # pragma: no cover
            raise RuntimeError("Boş port bulunamadı.")

        self._thread = threading.Thread(
            target=self._sunucu.serve_forever, name="arayuz", daemon=True
        )
        self._thread.start()
        logger.info("Arayüz açıldı: %s", self.adres)
        return self.adres

    def tarayicida_ac(self) -> None:
        """
        Adresi elle kopyalamak jetonun düşmesine yol açıyordu, o yüzden
        tarayıcıyı gövde açar. Ama bunu `baslat()` yapmaz: testler
        arayüzü defalarca ayağa kaldırıyor ve her seferinde yeni bir
        sekme açılıyordu. Sekme açmak bir KULLANICI eylemidir; onu
        `/arayuz` komutu ister.
        """
        try:
            import webbrowser

            webbrowser.open_new_tab(self.adres)
        except Exception as exc:  # noqa: BLE001
            logger.info("Tarayıcı açılamadı (%s) — adresi elle açın.", exc)

    def durdur(self) -> None:
        if self._sunucu is None:
            return
        self._sunucu.shutdown()
        self._sunucu.server_close()
        self._sunucu = None
        logger.info("Arayüz kapandı.")

    # ------------------------------------------------------------------ #
    # Veri
    # ------------------------------------------------------------------ #

    def menuler(self) -> list:
        """
        Menüyü defterden üretir. Yalnızca `menu` alanı dolu Node'lar
        VE Plugin'ler (Bölüm 65 — önceden yalnızca Node'a bakıyordu,
        Plugin'in `menu` alanı doluysa bile sol panelde hiç görünmüyordu).
        Bir `mod` menüye giremez (kayıt anında da engellenir).
        """
        gruplar: dict = {}
        # Kullanıcı bir Node'u/Plugin'i arayüzden gizlemiş olabilir.
        # Kayıtlı kalır, Dispatcher kullanmaya devam eder; yalnızca
        # kullanıcı doğrudan tıklayamaz.
        gizliler = set(getattr(self.config, "menu_gizli", []) or [])
        for node in self.defter.nodelar:
            if node.ad in gizliler:
                continue
            menuler = menuleri_coz(getattr(node, "menu", ""))
            if not menuler or getattr(node, "tur", "") == MOD:
                continue
            # Aynı Node birden fazla menüde görünebilir (S-06). Kopya
            # değil, aynı Node'a iki kısayol.
            for menu in menuler:
                gruplar.setdefault(menu, []).append(
                    {
                        "ad": node.ad,
                        "etiket": (getattr(node, "etiket", "") or node.ad),
                        "aciklama": node.aciklama or node.tetik_ifadesi,
                        "agirlik": node.agirlik,
                        "parametreler": sozluk_listesi(node.parametreler),
                        "tur": "node",
                    }
                )

        for kayit in (self.parca_defteri.pluginler.values() if self.parca_defteri else []):
            plugin = kayit.plugin
            if plugin.ad in gizliler or not getattr(plugin, "arayuz", True):
                continue
            menuler = menuleri_coz(getattr(plugin, "menu", ""))
            if not menuler:
                continue
            for menu in menuler:
                gruplar.setdefault(menu, []).append(
                    {
                        "ad": plugin.ad,
                        "etiket": (getattr(plugin, "baslik", "") or plugin.ad),
                        "aciklama": plugin.aciklama or plugin.tetik_ifadesi,
                        "agirlik": None,
                        "parametreler": sozluk_listesi(getattr(plugin, "parametreler", {})),
                        "tur": "plugin",
                        "calisabilir": kayit.calisabilir,
                        "eksik": list(kayit.eksik_nodelar),
                        "ozel_arayuz": bool(getattr(plugin, "arayuz_dosyasi", "")),
                    }
                )

        return [
            {"baslik": baslik, "nodelar": sorted(n, key=lambda x: x["etiket"])}
            for baslik, n in sorted(gruplar.items())
        ]

    def model_bilgisi(self) -> dict:
        """
        Bölüm 80 — arayüzden model değiştirme. `/model` terminal
        komutuyla aynı kaynaktan okur (`client.list_available()`),
        elle tutulan ayrı bir liste yok.
        """
        if self.config is None:
            return {"hafif": None, "agir": None, "kurulu": []}
        try:
            kurulu = self.pipeline.model_client.list_available()
        except Exception as exc:  # noqa: BLE001
            return {
                "hafif": getattr(self.config, "hafif_model", None),
                "agir": getattr(self.config, "agir_model", None),
                "kurulu": [],
                "hata": f"model listesi alınamadı: {exc}",
            }
        return {
            "hafif": getattr(self.config, "hafif_model", None),
            "agir": getattr(self.config, "agir_model", None),
            "kurulu": kurulu,
        }

    def model_ayarla(self, rol: str, ad: str) -> dict:
        """
        `/model hafif|agir <ad>` ile birebir aynı mantık — terminaldeki
        `_handle_model_command`'ın arayüz karşılığı. Seçim
        `ayarlar.yaml`'a yazılır, sonraki açılışlarda da geçerli olur.
        """
        rol = "hafif" if rol == "hafif" else ("agir" if rol in ("agir", "ağır") else "")
        if rol not in ("hafif", "agir"):
            return {"hata": "rol 'hafif' ya da 'agir' olmalı"}
        if self.config is None:
            return {"hata": "config yok"}

        try:
            kurulu = self.pipeline.model_client.list_available()
        except Exception as exc:  # noqa: BLE001
            return {"hata": f"model listesi alınamadı: {exc}"}

        secim = ad if ad in kurulu else next(
            (k for k in kurulu if k.split(":", 1)[0] == ad), None
        )
        if secim is None:
            return {"hata": f"'{ad}' motorda kurulu değil"}

        alan = "hafif_model" if rol == "hafif" else "agir_model"
        setattr(self.config, alan, secim)
        try:
            Ayarlar(self.config.ayarlar_path).model_yaz(rol, secim)
        except Exception as exc:  # noqa: BLE001
            return {"hata": f"model '{secim}' oldu ama kaydedilemedi: {exc}"}
        return {"tamam": True, "rol": rol, "model": secim}

    def durum(self) -> dict:
        gizli = [
            n.ad
            for n in self.defter.nodelar
            if not menuleri_coz(getattr(n, "menu", ""))
        ]
        return {
            "menuler": self.menuler(),
            "gizli_node_sayisi": len(gizli),
            "gizli_nodelar": sorted(gizli),
            "model": {
                "hafif": getattr(self.config, "hafif_model", None),
                "agir": getattr(self.config, "agir_model", None),
            }
            if self.config
            else {},
            "projeler": sorted(self.hafiza.read_index()) if self.hafiza else [],
            "ust_menu": self.ust_menu(),
        }

    # ------------------------------------------------------------------ #
    # Eylemler
    # ------------------------------------------------------------------ #

    def node_ekrani(self) -> dict:
        """
        Node ekranının tüm verisi. HER ÇAĞRIDA klasörler yeniden
        taranır: kullanıcı dosya eklemiş olabilir, ekran açıkken
        değişen bir şeyi göstermemek yanıltıcı olur.
        """
        from ..node_defteri import NodeDefteri
        from ..parametre import menuleri_coz

        pk = self.paketleyici
        gizliler = set(getattr(self.config, "menu_gizli", []) or [])

        kurulular = []
        for node in self.defter.nodelar:
            menuler = menuleri_coz(getattr(node, "menu", ""))
            kurulular.append(
                {
                    "ad": node.ad,
                    "etiket": getattr(node, "etiket", "") or node.ad,
                    "aciklama": node.aciklama or node.tetik_ifadesi,
                    "agirlik": node.agirlik,
                    "tur": getattr(node, "tur", "plugin"),
                    "menuler": menuler,
                    # Menüsü olmayan bir Node arayüze zaten eklenemez;
                    # "gizli" yalnızca menüsü olanlar için anlamlı.
                    "arayuzde": bool(menuler) and node.ad not in gizliler,
                    "menuye_eklenebilir": bool(menuler),
                }
            )

        bekleyenler = []
        if pk is not None:
            for yol in pk.gelenler():
                bekleyenler.append(
                    {"ad": yol.stem, "dosya": yol.name, "paket": yol.suffix == ".zip"}
                )

        return {
            "organlar": self._organ_listesi(),
            "pluginler": self._plugin_listesi(),
            "kurulular": sorted(kurulular, key=lambda n: n["ad"]),
            "bekleyenler": sorted(bekleyenler, key=lambda n: n["ad"]),
            "cakismalar": list(getattr(self.defter, "cakismalar", [])),
            "redler": [
                {"ad": r.ad, "kaynak": r.kaynak, "sebep": r.sebep}
                for r in getattr(self.defter, "redler", [])
            ],
        }

    # ------------------------------------------------------------------ #
    # Node yazma (arayüzden)
    # ------------------------------------------------------------------ #

    def uretim_basla(self, istek: str, derin: bool = False) -> dict:
        """
        Arayüzden Node yazma. Terminaldeki akışın aynısı: çözümle →
        (istenirse) hazır çözüm ara → sor → yaz.

        Uzun sürer; her adım olay akışına düşer ki kullanıcı boş ekrana
        bakmasın.
        """
        if self.uretim_hatti is None:
            return {"hata": "üretim hattı yok"}
        if not istek.strip():
            return {"hata": "boş istek"}

        with self._kilit:
            try:
                self._akisa("bilgi", "istek çözümleniyor…")
                durum = self.uretim_hatti.basla(istek)
                arastirma = None
                if derin or self.uretim_hatti.arastirmaci is not None:
                    self._akisa(
                        "bilgi", "hazır çözüm aranıyor%s…" % (" (derin)" if derin else "")
                    )
                    arastirma = self.uretim_hatti.arastir(derin=derin)
            except Exception as exc:  # noqa: BLE001
                logger.exception("Üretim başlatılamadı")
                return {"hata": str(exc)}

        self._uretim_durumu = durum
        return {
            "asama": durum.asama,
            "mesaj": durum.mesaj,
            "gecmis_kaniti": durum.gecmis_kaniti,
            "kapsam_uyarisi": getattr(durum, "kapsam_uyarisi", ""),
            "isler": [
                {
                    "ad": i.ad,
                    "aciklama": i.aciklama,
                    "tur": i.parca_turu,
                    "tur_gerekce": i.tur_gerekce,
                    "durum": i.durum,
                    "mevcut": i.mevcut,
                }
                for i in durum.isler
            ],
            "sorular": [
                {
                    "anahtar": s.anahtar,
                    "metin": s.metin,
                    "secenekler": list(s.secenekler),
                    "zorunlu": s.zorunlu,
                    "aciklama": s.aciklama,
                }
                for s in durum.sorular
            ],
            "arastirma": self._arastirma_sozlugu(arastirma),
        }

    @staticmethod
    def _arastirma_sozlugu(arastirma) -> Optional[dict]:
        if arastirma is None:
            return None
        return {
            "bos": arastirma.bos,
            "rapor": arastirma.rapor(),
            "tavsiye": arastirma.tavsiye,
            "tavsiye_gerekce": arastirma.tavsiye_gerekce,
            "adaylar": [
                {
                    "ad": a.ad,
                    "link": a.link,
                    "aciklama": a.aciklama,
                    "yildiz": a.yildiz,
                    "yasli": a.yasli_mi,
                    "nitelik": a.nitelik,
                    "puan": a.puan,
                    "ozet": a.ozet,
                    "karsilar": a.karsilar,
                    "karsilamaz": a.karsilamaz,
                    "ekstra": a.ekstra,
                }
                for a in arastirma.adaylar
            ],
        }

    def uretim_onayla(self, cevaplar: dict, hazir_aday=0) -> dict:
        """Soruları cevapla ve üretimi başlat."""
        if self.uretim_hatti is None:
            return {"hata": "üretim hattı yok"}

        with self._kilit:
            try:
                # Birden fazla aday seçilebilir: kullanıcı "1 ve 3"
                # diyebilmeli, tek seçime zorlanmamalı.
                siralar = (
                    hazir_aday if isinstance(hazir_aday, list) else [hazir_aday]
                )
                secilenler = []
                if self.uretim_hatti.son_arastirma:
                    adaylar = self.uretim_hatti.son_arastirma.adaylar
                    for ham in siralar:
                        try:
                            sira = int(ham)
                        except (TypeError, ValueError):
                            continue
                        if 1 <= sira <= len(adaylar):
                            secilenler.append(adaylar[sira - 1])

                if secilenler:
                    liste = "\n".join(
                        f"- {a.ad} ({a.link})" for a in secilenler
                    )
                    self.uretim_hatti.istek += (
                        "\n\nHAZIR ÇÖZÜM KULLAN — şu araçları SARMALA, "
                        "sıfırdan yazma:\n" + liste + "\n"
                        "Kurulu değillerse anlaşılır bir NodeHatasi ver ve "
                        "kurulum komutunu söyle."
                    )
                    self._akisa(
                        "bilgi",
                        "sarmalanacak: " + ", ".join(a.ad for a in secilenler),
                    )

                durum = self.uretim_hatti.cevapla(cevaplar or {})
                if durum.asama != "onay":
                    return {"asama": durum.asama, "mesaj": durum.mesaj}

                self._akisa("bilgi", "Node yazılıyor (ağır model)…")
                durum = self.uretim_hatti.onayla()
            except Exception as exc:  # noqa: BLE001
                logger.exception("Üretim başarısız")
                return {"hata": str(exc)}

        sonuclar = []
        for s in durum.sonuclar:
            sonuclar.append(
                {
                    "ad": s.ad,
                    "basarili": s.basarili,
                    "tur": s.parca_turu,
                    "klasor": s.hedef_klasor or "nodes",
                    "mesaj": s.mesaj,
                    "deneme": s.deneme_sayisi,
                    "sorunlar": list(s.sorunlar[:4]),
                }
            )
            self._akisa(
                "adim" if s.basarili else "hata",
                "%s → %s (%s/)" % (s.ad, "başarılı" if s.basarili else "başarısız",
                                   s.hedef_klasor or "nodes"),
            )
        return {"asama": "bitti", "sonuclar": sonuclar}

    def _organ_listesi(self) -> list:
        pd = self.parca_defteri
        if pd is None:
            return []
        acik = getattr(self.config, "organlar", {}) or {}
        return sorted(
            (
                {"ad": ad, "acik": bool(acik.get(ad, False))}
                for ad in pd.organlar
            ),
            key=lambda o: o["ad"],
        )

    def _plugin_listesi(self) -> list:
        from ..parametre import menuleri_coz

        pd = self.parca_defteri
        if pd is None:
            return []
        tercihler = getattr(self.config, "plugin_gorunurluk", {}) or {}
        sonuc = []
        for ad, kayit in pd.pluginler.items():
            p = kayit.plugin
            tercih = tercihler.get(ad) or {}
            sonuc.append(
                {
                    "ad": ad,
                    "baslik": getattr(p, "baslik", "") or ad,
                    "aciklama": getattr(p, "aciklama", ""),
                    "surum": getattr(p, "surum", ""),
                    "menuler": menuleri_coz(getattr(p, "menu", "")),
                    # Kullanıcı tercihi varsa o, yoksa plugin'in
                    # varsayılanı geçerlidir.
                    "arayuz": bool(tercih.get("arayuz", getattr(p, "arayuz", True))),
                    "ust_menu": bool(
                        tercih.get("ust_menu", getattr(p, "ust_menu", False))
                    ),
                    "calisabilir": kayit.calisabilir,
                    "eksik": list(kayit.eksik_nodelar),
                    "parametreler": sozluk_listesi(getattr(p, "parametreler", {})),
                    "ozel_arayuz": bool(getattr(p, "arayuz_dosyasi", "")),
                    # aracSec/aracCalistir bu alana bakarak /api/node
                    # ile /api/plugin arasında seçim yapıyor (Bölüm 66,
                    # 77) — üst menü de artık aynı yolu kullanıyor.
                    "tur": "plugin",
                    "etiket": getattr(p, "baslik", "") or ad,
                }
            )
        return sorted(sonuc, key=lambda p: p["ad"])

    def plugin_gorunurluk(self, ad: str, arayuz: bool, ust_menu: bool) -> dict:
        """Plugin'i araç menüsüne ve/veya üst menüye koyar/kaldırır."""
        from ..ayarlar import Ayarlar

        if self.config is None:
            return {"hata": "yapılandırma yok"}
        try:
            Ayarlar(self.config.ayarlar_path).plugin_gorunurluk(ad, arayuz, ust_menu)
        except Exception as exc:  # noqa: BLE001
            return {"hata": str(exc)}
        tablo = dict(getattr(self.config, "plugin_gorunurluk", {}) or {})
        tablo[ad] = {"arayuz": bool(arayuz), "ust_menu": bool(ust_menu)}
        self.config.plugin_gorunurluk = tablo
        return {"tamam": True, "arayuz": arayuz, "ust_menu": ust_menu}

    def ust_menu(self) -> list:
        """Üst menüye konmuş plugin'ler — ana sayfa bunu gösterir."""
        return [p for p in self._plugin_listesi() if p["ust_menu"]]

    def node_tara(self) -> dict:
        """
        Klasörleri yeniden tarar — ekran açıkken eklenen dosya da
        görünsün.

        Klasörler PAKETLEYİCİDEN alınır, sabit kodlanmaz: aksi halde
        farklı bir kök ile kurulan bir gövde (ya da test) yanlış yeri
        tarar ve sessizce boş sonuç verir.
        """
        from pathlib import Path as _Path

        if self.paketleyici is not None:
            gelen = self.paketleyici.gelen_kutusu
            kurulu = self.paketleyici.kurulu_dizin
        else:
            kok = _Path(__file__).resolve().parent.parent.parent
            gelen, kurulu = kok / "nodes", kok / "nodes_kurulu"

        with self._kilit:
            self.defter.__init__()
            self.defter.klasoru_tara(gelen, oncelik=0)
            self.defter.klasoru_tara(kurulu, oncelik=10)
        return self.node_ekrani()

    def node_kur(self, ad: str) -> dict:
        if self.paketleyici is None:
            return {"hata": "paketleyici yok"}
        with self._kilit:
            try:
                sonuc = self.paketleyici.yukle(ad)
            except Exception as exc:  # noqa: BLE001
                return {"hata": str(exc)}
        self._akisa("bilgi", f"'{sonuc.ad}' kuruldu")
        return {"tamam": True, "ad": sonuc.ad, "notlar": sonuc.notlar}

    def node_kaldir(self, ad: str) -> dict:
        if self.paketleyici is None:
            return {"hata": "paketleyici yok"}
        with self._kilit:
            if not self.paketleyici.kaldir(ad):
                return {"hata": f"'{ad}' kurulu değil"}
        self._akisa("bilgi", f"'{ad}' kaldırıldı")
        return {"tamam": True}

    def menu_gizle(self, ad: str, gizle: bool) -> dict:
        """
        Arayüzden gizler/gösterir. Node DOSYASINA dokunulmaz ve Node
        sistemde kalır: Dispatcher onu kullanmaya devam eder, yalnızca
        kullanıcı doğrudan tıklayamaz.
        """
        from ..ayarlar import Ayarlar

        if self.config is None:
            return {"hata": "yapılandırma yok"}
        try:
            Ayarlar(self.config.ayarlar_path).menu_gizle(ad, gizle)
        except Exception as exc:  # noqa: BLE001
            return {"hata": str(exc)}

        gizliler = set(getattr(self.config, "menu_gizli", []) or [])
        gizliler.add(ad) if gizle else gizliler.discard(ad)
        self.config.menu_gizli = sorted(gizliler)
        return {"tamam": True, "arayuzde": not gizle}

    def _akisa(self, tur: str, metin: str) -> None:
        if self.olay_akisi is not None:
            self.olay_akisi.ekle(tur, metin)

    def model_olcumu(self) -> dict:
        """
        Kurulu modelleri ölçer ve öneriyi döndürür. HİÇBİR ŞEY
        DEĞİŞTİRMEZ: rol ataması ve model silme kullanıcı kararıdır,
        arayüz yalnızca gösterir.
        """
        from ..model_olcer import ModelOlcer, silme_komutlari

        with self._kilit:
            try:
                rapor = ModelOlcer(self.pipeline.model_client).olc()
            except Exception as exc:  # noqa: BLE001
                logger.error("Model ölçümü başarısız: %s", exc)
                return {"hata": str(exc)}

        return {
            "modeller": [
                {
                    "ad": o.ad,
                    "boyut": o.boyut_gb,
                    "yerlesim": o.yerlesim,
                    "sohbet": round(o.sohbet.sure, 1),
                    "karar": round(o.karar.sure, 1),
                    "kod": round(o.kod.sure, 1),
                    "json": o.karar.gecerli and o.kod.gecerli,
                    "hata": o.hata,
                }
                for o in rapor.olcumler
            ],
            "hafif_oneri": rapor.hafif_oneri,
            "agir_oneri": rapor.agir_oneri,
            "simdiki": {
                "hafif": getattr(self.config, "hafif_model", None),
                "agir": getattr(self.config, "agir_model", None),
            }
            if self.config
            else {},
            "silme_komutlari": silme_komutlari(rapor),
        }

    def sohbet(self, mesaj: str) -> dict:
        """Terminaldeki akışın aynısı: önce komut mu diye bakılır (Bölüm
        75), değilse slot -> model -> cevap."""
        if not mesaj.strip():
            return {"hata": "boş mesaj"}
        if self.komut_koprusu is not None:
            try:
                komut_cevabi = self.komut_koprusu(mesaj)
            except Exception as exc:  # noqa: BLE001
                logger.error("Arayüz komut köprüsü hatası: %s", exc)
                komut_cevabi = None
            if komut_cevabi is not None:
                return {"cevap": komut_cevabi}
        try:
            # Pipeline kendi kilidini alıyor; burada tekrar almak
            # gereksiz (RLock olduğu için zararsız ama yanıltıcı).
            cevap = self.pipeline.handle(mesaj)
        except Exception as exc:  # noqa: BLE001
            logger.error("Arayüz sohbet hatası: %s", exc)
            return {"hata": str(exc)}
        return {"cevap": cevap}

    def node_calistir(self, ad: str, parametreler: dict) -> dict:
        """
        Düğmeye basmak = tetikleyici. Dispatcher devreye girmez, Node
        doğrudan çalışır — kullanıcı zaten hangisini istediğini söyledi.
        """
        node = self.defter.bul(ad)
        if node is None:
            return {"hata": f"'{ad}' diye bir Node yok"}
        if getattr(node, "tur", "") == MOD:
            return {"hata": f"'{ad}' bir mod, tek başına çalışamaz"}

        baglam = NodeBaglam(modele_sor=self._modele_sor(node))
        girdi = NodeGirdi(
            metin=parametreler.get("_metin", ""),
            parametreler={k: str(v) for k, v in parametreler.items()
                          if k != "_metin"},
        )
        yol = self.defter.yol(ad) if self.yurutucu else None
        with self._kilit:
            if self.yurutucu is not None and yol is not None:
                # Ayrı süreçte, zaman aşımıyla (B-01).
                sonuc = self.yurutucu.calistir(
                    node,
                    yol,
                    metin=parametreler.get("_metin", ""),
                    parametreler=girdi.parametreler,
                )
                if sonuc.gecti:
                    return {"cikti": sonuc.cikti}
                return {"hata": sonuc.hata}
            try:
                cikti = node.calistir(girdi, baglam)
            except NodeHatasi as hata:
                return {"hata": str(hata)}
            except Exception as exc:  # noqa: BLE001
                logger.exception("Node arayüzden çalışırken patladı: %s", ad)
                return {"hata": f"beklenmedik hata: {exc}"}
        return {"cikti": cikti}

    def _modele_sor(self, node):
        agirlik = getattr(node, "agirlik", "hafif")

        def sor(prompt: str, resimler=None) -> str:
            if resimler:
                return self.pipeline.model_client.gorsel_sor(
                    prompt, resimler, agirlik=agirlik
                )
            return self.pipeline.model_client.send(
                [{"role": "user", "content": prompt}], agirlik=agirlik
            )

        return sor

    def plugin_calistir(self, ad: str, parametreler: dict) -> dict:
        """
        Düğmeye basmak = tetikleyici, Node'daki ile aynı fikir. Plugin'in
        kendisi ayrı süreçte çalışmaz (PLUGIN_YAZMA.md Bölüm 4); ağır işi
        zaten `node_calistir` köprüsü üzerinden çağırdığı Node'lar
        üstlenir, onlar B-01 korumasıyla ayrı süreçte çalışır.
        """
        if self.parca_defteri is None:
            return {"hata": "plugin sistemi bu gövdede kurulu değil"}
        kayit = self.parca_defteri.plugin_bul(ad)
        if kayit is None:
            return {"hata": f"'{ad}' diye bir plugin yok"}
        if not kayit.calisabilir:
            return {
                "hata": (
                    f"'{ad}' eksik Node'lara bağımlı: "
                    + ", ".join(kayit.eksik_nodelar)
                )
            }

        girdi = NodeGirdi(
            metin=parametreler.get("_metin", ""),
            parametreler={k: str(v) for k, v in parametreler.items()
                          if k != "_metin"},
        )
        baglam = self._plugin_baglam()
        with self._kilit:
            try:
                cikti = kayit.plugin.calistir(girdi, baglam)
            except NodeHatasi as hata:
                return {"hata": str(hata)}
            except Exception as exc:  # noqa: BLE001
                logger.exception("Plugin arayüzden çalışırken patladı: %s", ad)
                return {"hata": f"beklenmedik hata: {exc}"}
        return {"cikti": cikti}

    def plugin_arayuzu(self, ad: str) -> dict:
        """
        Bölüm 65 — plugin kendi `arayuz_dosyasi` alanını doldurduysa,
        o dosyanın İÇERİĞİNİ döner (frontend bunu popup/iframe'e
        koyacak — o bağlantı henüz yapılmadı, bu yalnızca backend).

        Güvenlik: `arayuz_dosyasi` bir dosya ADI olmalı, yol değil —
        `/`, `\\`, `..` içeremez. Plugin'in KENDİ klasörünün dışına
        çıkılamaz.
        """
        if self.parca_defteri is None:
            return {"hata": "plugin sistemi bu gövdede kurulu değil"}
        kayit = self.parca_defteri.plugin_bul(ad)
        if kayit is None:
            return {"hata": f"'{ad}' diye bir plugin yok"}

        dosya_adi = getattr(kayit.plugin, "arayuz_dosyasi", "")
        if not dosya_adi:
            return {"hata": f"'{ad}' plugin'inin kendi arayüzü yok"}
        if "/" in dosya_adi or "\\" in dosya_adi or ".." in dosya_adi:
            return {"hata": "geçersiz arayuz_dosyasi — yalnızca dosya adı olmalı"}

        plugin_klasoru = Path(kayit.yol).resolve().parent
        hedef = (plugin_klasoru / dosya_adi).resolve()
        if plugin_klasoru not in hedef.parents and hedef != plugin_klasoru:
            return {"hata": "geçersiz arayuz_dosyasi — klasör dışına çıkıyor"}
        if not hedef.is_file():
            return {"hata": f"'{dosya_adi}' bulunamadı"}

        try:
            return {"html": hedef.read_text(encoding="utf-8")}
        except OSError as exc:
            return {"hata": f"okunamadı: {exc}"}

    def _plugin_baglam(self) -> PluginBaglam:
        """
        `node_calistir` köprüsü doğrudan `self.node_calistir`'i çağırır —
        yürütücü varsa ayrı süreç yolu (B-01) burada da otomatik devreye
        girer, ayrıca yazmaya gerek yok. `_kilit` RLock olduğu için
        Plugin'in kendi kilidiyle iç içe çağrı güvenlidir (yeniden giriş).
        """

        def node_calistir_bridge(ad: str, alt_parametreler: dict) -> str:
            sonuc = self.node_calistir(ad, dict(alt_parametreler))
            if "hata" in sonuc:
                raise NodeHatasi(sonuc["hata"])
            return sonuc.get("cikti", "")

        def modele_sor(prompt: str, resimler=None) -> str:
            if resimler:
                return self.pipeline.model_client.gorsel_sor(
                    prompt, resimler, agirlik="hafif"
                )
            return self.pipeline.model_client.send(
                [{"role": "user", "content": prompt}], agirlik="hafif"
            )

        return PluginBaglam(modele_sor=modele_sor, node_calistir=node_calistir_bridge)


class _Islemci(BaseHTTPRequestHandler):
    arayuz: Arayuz = None  # baslat() içinde doldurulur
    server_version = "Govde"

    def log_message(self, *args):  # sessiz: kendi loglamamız var
        pass

    # ------------------------------------------------------------------ #

    def _jeton_gecerli(self, sorgu: dict) -> bool:
        gelen = (sorgu.get("jeton") or [""])[0]
        if gelen:
            return secrets.compare_digest(gelen, self.arayuz.jeton)
        baslik = self.headers.get("X-Govde-Jeton", "")
        return bool(baslik) and secrets.compare_digest(baslik, self.arayuz.jeton)

    def _403(self) -> None:
        govde = (
            '<!DOCTYPE html><html lang="tr"><head>'
            '<meta charset="utf-8"><title>Gövde</title></head>'
            '<body style="font-family:system-ui;padding:2rem">'
            "<h2>Jeton gerekli</h2>"
            "<p>Bu sayfa yalnızca terminalde yazılan tam adresle açılır. "
            "Adresin sonundaki <code>?jeton=…</code> kısmı eksik.</p>"
            "<p>Terminalde <code>/arayuz</code> yazın.</p>"
            "</body></html>"
        ).encode("utf-8")
        self.send_response(403)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(govde)))
        self.end_headers()
        self.wfile.write(govde)

    def _sayfa_yolla(self, yol) -> None:
        try:
            sayfa = yol.read_text(encoding="utf-8")
        except OSError:
            self.send_response(500)
            self.end_headers()
            return
        govde = sayfa.replace("__JETON__", self.arayuz.jeton).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        # Jeton adres satırında; başka bir siteye Referer olarak gitmesin.
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Length", str(len(govde)))
        self.end_headers()
        self.wfile.write(govde)

    def _yolla(self, veri, kod: int = 200) -> None:
        govde = json.dumps(veri, ensure_ascii=False).encode("utf-8")
        self.send_response(kod)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(govde)))
        self.end_headers()
        self.wfile.write(govde)

    def _html_yolla(self, sonuc: dict) -> None:
        """
        `plugin_arayuzu()`'nun sonucunu ham HTML olarak gönderir —
        `window.open(...)` bu URL'e doğrudan gidebilsin diye (Bölüm 65).
        Hata varsa JSON değil, okunabilir küçük bir HTML sayfası
        gönderilir — popup'ta ham JSON görünmesin diye.
        """
        if "hata" in sonuc:
            govde = (
                "<!doctype html><meta charset='utf-8'>"
                "<body style='font:14px sans-serif;padding:20px;color:#e06c75'>"
                + kacisla_html(sonuc["hata"]) + "</body>"
            ).encode("utf-8")
            self.send_response(404)
        else:
            govde = sonuc.get("html", "").encode("utf-8")
            self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Length", str(len(govde)))
        self.end_headers()
        self.wfile.write(govde)

    def do_GET(self):
        parca = urlparse(self.path)
        sorgu = parse_qs(parca.query)

        if parca.path == "/nodeler":
            if not self._jeton_gecerli(sorgu):
                self._403()
                return
            self._sayfa_yolla(SAYFA_YOLU.parent / "nodeler.html")
            return

        if parca.path in ("/", "/index.html"):
            if not self._jeton_gecerli(sorgu):
                self._403()
                return
            self._sayfa_yolla(SAYFA_YOLU)
            return

        if not self._jeton_gecerli(sorgu):
            self._yolla({"hata": "jeton geçersiz"}, 403)
            return

        if parca.path == "/api/olaylar":
            sonra = int((sorgu.get("sonra") or ["0"])[0] or 0)
            self._yolla(
                self.arayuz.olay_akisi.sonrasi(sonra)
                if self.arayuz.olay_akisi
                else {"olaylar": [], "son_sira": 0}
            )
            return

        if parca.path == "/api/nodeler":
            self._yolla(self.arayuz.node_tara())
            return

        if parca.path == "/api/olcum":
            self._yolla(self.arayuz.model_olcumu())
            return

        if parca.path == "/api/durum":
            self._yolla(self.arayuz.durum())
            return

        if parca.path == "/api/model":
            self._yolla(self.arayuz.model_bilgisi())
            return

        if parca.path == "/api/plugin/arayuz":
            ad = (sorgu.get("ad") or [""])[0]
            sonuc = self.arayuz.plugin_arayuzu(ad)
            self._html_yolla(sonuc)
            return

        self._yolla({"hata": "bulunamadı"}, 404)

    def do_POST(self):
        parca = urlparse(self.path)
        sorgu = parse_qs(parca.query)
        if not self._jeton_gecerli(sorgu):
            self._yolla({"hata": "jeton geçersiz"}, 403)
            return

        uzunluk = int(self.headers.get("Content-Length") or 0)
        try:
            veri = json.loads(self.rfile.read(uzunluk).decode("utf-8")) if uzunluk else {}
        except (ValueError, UnicodeDecodeError):
            self._yolla({"hata": "geçersiz JSON"}, 400)
            return

        if parca.path == "/api/sohbet":
            self._yolla(self.arayuz.sohbet(str(veri.get("mesaj", ""))))
            return

        if parca.path == "/api/node/kur":
            self._yolla(self.arayuz.node_kur(str(veri.get("ad", ""))))
            return

        if parca.path == "/api/node/kaldir":
            self._yolla(self.arayuz.node_kaldir(str(veri.get("ad", ""))))
            return

        if parca.path == "/api/uretim/basla":
            self._yolla(
                self.arayuz.uretim_basla(
                    str(veri.get("istek", "")), bool(veri.get("derin", False))
                )
            )
            return

        if parca.path == "/api/uretim/onayla":
            self._yolla(
                self.arayuz.uretim_onayla(
                    veri.get("cevaplar") or {}, veri.get("hazir_aday") or 0
                )
            )
            return

        if parca.path == "/api/plugin/gorunurluk":
            self._yolla(
                self.arayuz.plugin_gorunurluk(
                    str(veri.get("ad", "")),
                    bool(veri.get("arayuz", True)),
                    bool(veri.get("ust_menu", False)),
                )
            )
            return

        if parca.path == "/api/model":
            self._yolla(
                self.arayuz.model_ayarla(
                    str(veri.get("rol", "")), str(veri.get("ad", ""))
                )
            )
            return

        if parca.path == "/api/node/menu":
            self._yolla(
                self.arayuz.menu_gizle(
                    str(veri.get("ad", "")), not bool(veri.get("arayuzde", True))
                )
            )
            return

        if parca.path == "/api/node":
            self._yolla(
                self.arayuz.node_calistir(
                    str(veri.get("ad", "")), veri.get("parametreler") or {}
                )
            )
            return

        if parca.path == "/api/plugin":
            self._yolla(
                self.arayuz.plugin_calistir(
                    str(veri.get("ad", "")), veri.get("parametreler") or {}
                )
            )
            return

        self._yolla({"hata": "bulunamadı"}, 404)
