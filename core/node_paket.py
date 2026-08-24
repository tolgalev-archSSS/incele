"""
Node Paketleri — Blender eklentisi mantığı
--------------------------------------------
Bir Node tek bir .py dosyası olarak da yaşayabilir, ama paylaşılacaksa
kendi kurallarını ve künyesini yanında taşımalıdır. Blender'da bir
eklenti nasıl zip olarak dağıtılıp "install" ile yerine konuyorsa,
burada da öyle.

İKİ KLASÖR — neden
-------------------
    nodes/          GELEN KUTUSU. Yeni yazılan ya da dışarıdan atılan
                    Node'lar buraya düşer. Sistemin "yeni bir şey var mı"
                    diye baktığı yer burasıdır.

    nodes_kurulu/   KURULU Node'lar. `/node yukle` gelen kutusundaki bir
                    Node'u (ya da bir .zip'i) buraya taşır.

Her ikisi de taranır — yoksa yeni yazdığın bir Node'u denemek için önce
kurmak zorunda kalırdın. Ayrım şudur: gelen kutusu geçicidir ve
karışıktır; kurulu klasör düzenlidir, künyelidir ve yedeklenebilir.

PAKET İÇERİĞİ
-------------
    <ad>.zip
      ├── <ad>.py         Node'un kendisi
      ├── node.yaml       künye: ad, sürüm, açıklama, ağırlık, kurallar
      └── KURALLAR.md     Node'un yazıldığı kural metninin kopyası

KURALLAR.md paketin içinde durur çünkü bir Node'un hangi sözleşmeye göre
yazıldığı, Node'un kendisi kadar önemlidir. Kurallar zamanla değişir;
paket, kendi döneminin kurallarını yanında taşır.

GÜVENLİK
--------
Kurulum, zip'i açıp dosyayı taşımaktan ibarettir — hiçbir kod
ÇALIŞTIRILMAZ. Kurulmadan önce `statik_denetim` uygulanır ve sonuç
kullanıcıya gösterilir. Kod ancak bir sonraki açılışta, defter klasörü
tararken import edilir.

Zip açarken yol kaçışına (`../`, mutlak yol) izin verilmez.
"""

from __future__ import annotations

import logging
import shutil
import zipfile
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import List, Optional

import yaml

from .node_yazar import Rapor, statik_denetim

logger = logging.getLogger("govde")

# Denetim bulgusu B-03: 60 KB'lık bir zip kurulduğunda diske 60 MB
# yazılıyordu. Sıkıştırma oranı kontrol edilmediği için klasik zip
# bombası mümkündü. Sınırlar bir Node paketi için fazlasıyla geniş;
# aşan bir paket zaten Node paketi değildir.
AZAMI_ACILMIS_BOYUT = 2 * 1024 * 1024      # tek dosya
AZAMI_TOPLAM_BOYUT = 5 * 1024 * 1024       # paketin tamamı
AZAMI_GIRDI_SAYISI = 50

KUNYE_ADI = "node.yaml"
KURALLAR_ADI = "KURALLAR.md"
PAKET_UZANTISI = ".zip"


class PaketHatasi(Exception):
    """Paketleme ya da kurulum sırasında oluşan hatalar."""


@dataclass
class Kunye:
    ad: str = ""
    surum: str = "1.0"
    aciklama: str = ""
    agirlik: str = ""
    tarih: str = ""
    kaynak: str = ""
    kurallar: str = ""  # paketteki kural metninin ilk satırı (kimlik)

    def sozluk(self) -> dict:
        return {
            "ad": self.ad,
            "surum": self.surum,
            "aciklama": self.aciklama,
            "agirlik": self.agirlik,
            "tarih": self.tarih,
            "kaynak": self.kaynak,
            "kurallar": self.kurallar,
        }


@dataclass
class KurulumSonucu:
    ad: str = ""
    hedef: Optional[Path] = None
    kunye: Optional[Kunye] = None
    rapor: Optional[Rapor] = None
    notlar: List[str] = field(default_factory=list)


class NodePaketleyici:
    def __init__(
        self,
        gelen_kutusu: Path,
        kurulu_dizin: Path,
        kurallar_yolu: Optional[Path] = None,
        paket_dizini: Optional[Path] = None,
        kurulmus_dizin: Optional[Path] = None,
    ):
        self.gelen_kutusu = Path(gelen_kutusu)
        self.kurulu_dizin = Path(kurulu_dizin)
        # Paylaşılmak üzere üretilen zip'ler burada durur. Kurulu klasöre
        # konsaydı, dağıtım dosyaları çalışan Node'ların arasına karışırdı.
        self.paket_dizini = Path(paket_dizini) if paket_dizini else self.kurulu_dizin.parent / "paketler"
        # Kurulan zip buraya taşınır: gelen kutusu yalnızca BEKLEYENLERİ
        # göstermeli. Silmek yerine saklamak, kaldırıldığında geri
        # koyabilmek için (Blender'daki add-on mantığı).
        self.kurulmus_dizin = (
            Path(kurulmus_dizin)
            if kurulmus_dizin
            else self.kurulu_dizin.parent / "kurulmus_zipler"
        )
        self.kurallar_yolu = Path(kurallar_yolu) if kurallar_yolu else None

    # ------------------------------------------------------------------ #
    # Listeleme
    # ------------------------------------------------------------------ #

    def gelenler(self) -> List[Path]:
        """Gelen kutusundaki kurulmamış Node dosyaları ve paketleri."""
        if not self.gelen_kutusu.is_dir():
            return []
        return sorted(
            p
            for p in self.gelen_kutusu.iterdir()
            if p.is_file()
            and not p.name.startswith("_")
            and p.suffix in (".py", PAKET_UZANTISI)
        )

    def kurulular(self) -> List[Kunye]:
        if not self.kurulu_dizin.is_dir():
            return []
        kunyeler = []
        for py in sorted(self.kurulu_dizin.glob("*.py")):
            if py.name.startswith("_"):
                continue
            kunyeler.append(self._kunye_oku(py))
        return kunyeler

    def _kunye_oku(self, py_yolu: Path) -> Kunye:
        kunye_yolu = py_yolu.with_suffix(".yaml")
        if not kunye_yolu.is_file():
            return Kunye(ad=py_yolu.stem, aciklama="(künyesiz)")
        try:
            veri = yaml.safe_load(kunye_yolu.read_text(encoding="utf-8")) or {}
        except (OSError, yaml.YAMLError):
            return Kunye(ad=py_yolu.stem, aciklama="(künye okunamadı)")
        return Kunye(
            ad=str(veri.get("ad", py_yolu.stem)),
            surum=str(veri.get("surum", "?")),
            aciklama=str(veri.get("aciklama", "")),
            agirlik=str(veri.get("agirlik", "")),
            tarih=str(veri.get("tarih", "")),
            kaynak=str(veri.get("kaynak", "")),
            kurallar=str(veri.get("kurallar", "")),
        )

    # ------------------------------------------------------------------ #
    # Paketleme
    # ------------------------------------------------------------------ #

    def paketle(self, ad: str, hedef_dizin: Optional[Path] = None) -> Path:
        """Bir Node'u paylaşılabilir .zip haline getirir."""
        kaynak = self._node_dosyasi_bul(ad)
        if kaynak is None:
            raise PaketHatasi(f"'{ad}' diye bir Node bulunamadı.")

        rapor = statik_denetim(kaynak)
        gercek_ad = rapor.ad or kaynak.stem

        hedef_dizin = Path(hedef_dizin or self.paket_dizini)
        hedef_dizin.mkdir(parents=True, exist_ok=True)
        zip_yolu = hedef_dizin / f"{gercek_ad}{PAKET_UZANTISI}"

        kunye = Kunye(
            ad=gercek_ad,
            surum="1.0",
            aciklama=_koddan_aciklama(kaynak),
            agirlik=_koddan_alan(kaynak, "agirlik"),
            tarih=date.today().isoformat(),
            kaynak=kaynak.name,
            kurallar=self._kurallar_kimligi(),
        )

        with zipfile.ZipFile(zip_yolu, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(f"{gercek_ad}.py", kaynak.read_text(encoding="utf-8"))
            zf.writestr(
                KUNYE_ADI,
                yaml.safe_dump(kunye.sozluk(), allow_unicode=True, sort_keys=False),
            )
            kurallar = self._kurallar_metni()
            if kurallar:
                zf.writestr(KURALLAR_ADI, kurallar)

        logger.info("Node paketlendi: %s", zip_yolu)
        return zip_yolu

    # ------------------------------------------------------------------ #
    # Kurulum
    # ------------------------------------------------------------------ #

    def yukle(self, hedef: str, guncelle: bool = False) -> KurulumSonucu:
        """
        Bir Node'u kurar. `hedef` şunlardan biri olabilir:
          - gelen kutusundaki bir Node adı        ("buyuk_harf")
          - bir .py dosya yolu
          - bir .zip paket yolu

        Kod ÇALIŞTIRILMAZ; yalnızca doğrulanır ve taşınır.
        """
        kaynak = self._kaynagi_coz(hedef)
        if kaynak is None:
            raise PaketHatasi(f"'{hedef}' bulunamadı.")

        if guncelle:
            # Aynı adla ikinci kurulum reddediliyordu; kullanıcı önce
            # 'kaldir' demek zorundaydı (B-11). Eskisi künyesiyle
            # arşivlenir, sonra yenisi kurulur.
            ad = self._paket_adi(kaynak)
            if ad and (self.kurulu_dizin / f"{ad}.py").is_file():
                self._arsivle(ad)

        if kaynak.suffix == PAKET_UZANTISI:
            sonuc = self._zipten_yukle(kaynak)
            self._zipi_arsivle(kaynak, sonuc)
            return sonuc
        return self._dosyadan_yukle(kaynak)

    def _zipi_arsivle(self, zip_yolu: Path, sonuc: "KurulumSonucu") -> None:
        """
        Kurulan zip'i gelen kutusundan `kurulmus_zipler/` altına taşır.
        Node kaldırıldığında buradan geri konur.
        """
        if zip_yolu.parent.resolve() != self.gelen_kutusu.resolve():
            return  # dışarıdan verilen yol; yerinde bırakılır
        try:
            self.kurulmus_dizin.mkdir(parents=True, exist_ok=True)
            hedef = self.kurulmus_dizin / f"{sonuc.ad or zip_yolu.stem}.zip"
            sayac = 2
            while hedef.exists():
                hedef = self.kurulmus_dizin / f"{sonuc.ad}_{sayac}.zip"
                sayac += 1
            zip_yolu.replace(hedef)
            sonuc.notlar.append(f"paket arşivlendi: {hedef.name}")
        except OSError as exc:  # pragma: no cover
            logger.warning("Zip arşivlenemedi: %s", exc)

    def _paket_adi(self, kaynak: Path) -> str:
        """Kurulacak Node'un adını dosyayı taşımadan öğrenir."""
        if kaynak.suffix == ".py":
            return statik_denetim(kaynak).ad or kaynak.stem
        try:
            with zipfile.ZipFile(kaynak) as zf:
                for ad in zf.namelist():
                    if ad == KUNYE_ADI:
                        veri = yaml.safe_load(zf.read(ad).decode("utf-8")) or {}
                        if veri.get("ad"):
                            return str(veri["ad"])
                for ad in zf.namelist():
                    if ad.endswith(".py"):
                        return Path(ad).stem
        except (zipfile.BadZipFile, OSError, yaml.YAMLError):
            pass
        return ""

    def _arsivle(self, ad: str) -> Optional[Path]:
        """
        Kurulu sürümü `nodes_kurulu/arsiv/` altına künyesiyle taşır.
        Silmek yerine arşivlemek: yeni sürüm kötü çıkarsa geri dönülebilir.
        """
        py = self.kurulu_dizin / f"{ad}.py"
        if not py.is_file():
            return None
        kunye = self._kunye_oku(py)
        arsiv = self.kurulu_dizin / "arsiv"
        arsiv.mkdir(parents=True, exist_ok=True)
        damga = date.today().isoformat()
        hedef = arsiv / f"{ad}_v{kunye.surum}_{damga}.py"
        sayac = 2
        while hedef.exists():
            hedef = arsiv / f"{ad}_v{kunye.surum}_{damga}_{sayac}.py"
            sayac += 1
        py.replace(hedef)
        py.with_suffix(".yaml").unlink(missing_ok=True)
        logger.info("Eski sürüm arşivlendi: %s", hedef)
        return hedef

    def _dosyadan_yukle(self, kaynak: Path) -> KurulumSonucu:
        rapor = statik_denetim(kaynak)
        ad = rapor.ad or kaynak.stem
        sonuc = KurulumSonucu(ad=ad, rapor=rapor)

        if not rapor.gecerli:
            raise PaketHatasi(
                "Node denetimden geçmedi: " + "; ".join(rapor.sorunlar)
            )

        hedef = self._hedef_yolu(ad)
        self.kurulu_dizin.mkdir(parents=True, exist_ok=True)
        shutil.move(str(kaynak), str(hedef))

        kunye = Kunye(
            ad=ad,
            surum="1.0",
            aciklama=_koddan_aciklama(hedef),
            agirlik=_koddan_alan(hedef, "agirlik"),
            tarih=date.today().isoformat(),
            kaynak=kaynak.name,
            kurallar=self._kurallar_kimligi(),
        )
        self._kunye_yaz(hedef, kunye)

        sonuc.hedef = hedef
        sonuc.kunye = kunye
        sonuc.notlar.append("gelen kutusundan kurulu klasöre taşındı")
        logger.info("Node kuruldu: %s", hedef)
        return sonuc

    def _zipten_yukle(self, zip_yolu: Path) -> KurulumSonucu:
        try:
            with zipfile.ZipFile(zip_yolu) as zf:
                adlar = zf.namelist()
                _yol_kacisini_denetle(adlar)
                _boyut_denetle(zf)

                py_adlari = [a for a in adlar if a.endswith(".py")]
                if not py_adlari:
                    raise PaketHatasi("Pakette .py dosyası yok.")
                if len(py_adlari) > 1:
                    raise PaketHatasi(
                        "Pakette birden fazla .py var; bir paket bir Node taşır."
                    )

                kod = zf.read(py_adlari[0]).decode("utf-8")
                kunye_veri = {}
                if KUNYE_ADI in adlar:
                    kunye_veri = yaml.safe_load(zf.read(KUNYE_ADI).decode("utf-8")) or {}
                paket_kurallari = (
                    zf.read(KURALLAR_ADI).decode("utf-8") if KURALLAR_ADI in adlar else ""
                )
        except zipfile.BadZipFile as exc:
            raise PaketHatasi(f"Bozuk zip: {exc}") from exc

        # Geçici bir dosyada denetle — hâlâ çalıştırma yok.
        self.gelen_kutusu.mkdir(parents=True, exist_ok=True)
        gecici = self.gelen_kutusu / f"_acilan_{zip_yolu.stem}.py"
        gecici.write_text(kod, encoding="utf-8")
        try:
            rapor = statik_denetim(gecici)
            ad = rapor.ad or str(kunye_veri.get("ad") or zip_yolu.stem)
            sonuc = KurulumSonucu(ad=ad, rapor=rapor)

            if not rapor.gecerli:
                raise PaketHatasi(
                    "Paketteki Node denetimden geçmedi: " + "; ".join(rapor.sorunlar)
                )

            hedef = self._hedef_yolu(ad)
            self.kurulu_dizin.mkdir(parents=True, exist_ok=True)
            hedef.write_text(kod, encoding="utf-8")
        finally:
            gecici.unlink(missing_ok=True)

        kunye = Kunye(
            ad=ad,
            surum=str(kunye_veri.get("surum", "1.0")),
            aciklama=str(kunye_veri.get("aciklama", _koddan_aciklama(hedef))),
            agirlik=str(kunye_veri.get("agirlik", _koddan_alan(hedef, "agirlik"))),
            tarih=date.today().isoformat(),
            kaynak=zip_yolu.name,
            kurallar=str(kunye_veri.get("kurallar", "")),
        )
        self._kunye_yaz(hedef, kunye)

        sonuc.hedef = hedef
        sonuc.kunye = kunye
        if paket_kurallari:
            (hedef.parent / f"{ad}_KURALLAR.md").write_text(
                paket_kurallari, encoding="utf-8"
            )
            sonuc.notlar.append("paketin kendi kural metni yanına konuldu")
        kendi = self._kurallar_kimligi()
        if kunye.kurallar and kendi and kunye.kurallar != kendi:
            sonuc.notlar.append(
                f"paket farklı bir kural sürümüne göre yazılmış ({kunye.kurallar})"
            )
        logger.info("Node paketten kuruldu: %s", hedef)
        return sonuc

    def kaldir(self, ad: str) -> bool:
        """
        Kurulu bir Node'u gelen kutusuna geri alır (silmez).

        Paketten kurulmuşsa zip'i de geri taşır: kullanıcı aynı paketi
        tekrar kurabilmeli, yeniden indirmek zorunda kalmamalı.
        """
        py = self.kurulu_dizin / f"{ad}.py"
        if not py.is_file():
            return False
        self.gelen_kutusu.mkdir(parents=True, exist_ok=True)

        arsivli = self.kurulmus_dizin / f"{ad}.zip"
        if arsivli.is_file():
            # Zip varsa .py'yi geri koymaya gerek yok: paket zaten içeriyor.
            arsivli.replace(self.gelen_kutusu / arsivli.name)
            py.unlink()
            logger.info("Node kaldırıldı, paketi gelen kutusuna alındı: %s", ad)
        else:
            shutil.move(str(py), str(self.gelen_kutusu / py.name))
            logger.info("Node kaldırıldı, gelen kutusuna alındı: %s", ad)

        py.with_suffix(".yaml").unlink(missing_ok=True)
        return True

    # ------------------------------------------------------------------ #

    def _hedef_yolu(self, ad: str) -> Path:
        hedef = self.kurulu_dizin / f"{ad}.py"
        if hedef.exists():
            raise PaketHatasi(
                f"'{ad}' zaten kurulu. Önce '/node kaldir {ad}' deyin."
            )
        return hedef

    def _kunye_yaz(self, py_yolu: Path, kunye: Kunye) -> None:
        py_yolu.with_suffix(".yaml").write_text(
            yaml.safe_dump(kunye.sozluk(), allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )

    def _kaynagi_coz(self, hedef: str) -> Optional[Path]:
        yol = Path(hedef).expanduser()
        if yol.is_file():
            return yol
        for dizin in (self.gelen_kutusu, self.kurulu_dizin):
            for uzanti in (".py", PAKET_UZANTISI):
                aday = dizin / f"{hedef}{uzanti}"
                if aday.is_file():
                    return aday
        return None

    def _node_dosyasi_bul(self, ad: str) -> Optional[Path]:
        for dizin in (self.kurulu_dizin, self.gelen_kutusu):
            aday = dizin / f"{ad}.py"
            if aday.is_file():
                return aday
        return None

    def _kurallar_metni(self) -> str:
        if self.kurallar_yolu and self.kurallar_yolu.is_file():
            try:
                return self.kurallar_yolu.read_text(encoding="utf-8")
            except OSError:
                return ""
        return ""

    def _kurallar_kimligi(self) -> str:
        """Kural metninin ilk başlığı — hangi sürüme göre yazıldığının izi."""
        metin = self._kurallar_metni()
        for satir in metin.splitlines():
            if satir.strip():
                return satir.strip().lstrip("# ").strip()
        return ""


# --------------------------------------------------------------------- #


def _boyut_denetle(zf: zipfile.ZipFile) -> None:
    """
    Açılmış boyutu AÇMADAN kontrol eder (B-03). `file_size` zip
    başlığından okunur; dosya diske yazılmadan karar verilir.
    """
    bilgiler = zf.infolist()
    if len(bilgiler) > AZAMI_GIRDI_SAYISI:
        raise PaketHatasi(
            f"Pakette {len(bilgiler)} girdi var, sınır {AZAMI_GIRDI_SAYISI}."
        )
    toplam = 0
    for bilgi in bilgiler:
        if bilgi.file_size > AZAMI_ACILMIS_BOYUT:
            raise PaketHatasi(
                f"'{bilgi.filename}' açıldığında "
                f"{bilgi.file_size // 1024} KB — sınır "
                f"{AZAMI_ACILMIS_BOYUT // 1024} KB."
            )
        toplam += bilgi.file_size
    if toplam > AZAMI_TOPLAM_BOYUT:
        raise PaketHatasi(
            f"Paket açıldığında {toplam // 1024} KB — sınır "
            f"{AZAMI_TOPLAM_BOYUT // 1024} KB."
        )


def _yol_kacisini_denetle(adlar: List[str]) -> None:
    for ad in adlar:
        p = Path(ad)
        if p.is_absolute() or ".." in p.parts:
            raise PaketHatasi(f"Pakette güvensiz yol var: {ad}")


def _koddan_alan(yol: Path, alan: str) -> str:
    import ast

    try:
        agac = ast.parse(yol.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return ""
    for dugum in ast.walk(agac):
        if isinstance(dugum, ast.Assign) and len(dugum.targets) == 1:
            hedef = dugum.targets[0]
            if isinstance(hedef, ast.Name) and hedef.id == alan:
                try:
                    deger = ast.literal_eval(dugum.value)
                except (ValueError, SyntaxError):
                    return ""
                return deger if isinstance(deger, str) else ""
    return ""


def _koddan_aciklama(yol: Path) -> str:
    return _koddan_alan(yol, "aciklama") or _koddan_alan(yol, "tetik_ifadesi")
