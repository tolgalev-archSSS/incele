"""
Node Yazar — ağır model taslak yazar, onayı insan verir
---------------------------------------------------------
Bölüm 15.1: bir Node'un KENDİSİNİ yazmak her zaman AĞIR modelle yapılır.
Sebep Node'un çalışma ağırlığı değil — bir Node tasarlamak bir mimari
karardır.

    /node yaz <istek>    -> nodes/taslak/ altına yazar
    /node taslak         -> denetim sonucunu gösterir
    /node onayla <ad>    -> nodes/ altına taşır
    /node sil <ad>       -> taslağı siler

ONAY KAPISI — neden var:
Üretilen Node `nodes/` altına düşerse açılışta import edilir ve TAM
PYTHON YETKİSİYLE çalışır. Sandbox yoktur. Doğrudan yazma izni vermek,
gövdenin kendisine sınırsız yetki verebilmesi demektir. Bu yüzden
`nodes/taslak/` **taranmaz**.

DENETİM STATİKTİR — neden:
Bir taslağı import ederek doğrulamak bile kodu çalıştırmaktır, yani onay
kapısını baypas eder. `statik_denetim` hiçbir şey çalıştırmaz; tamamen
AST üzerinde çalışır. Bunun testi ayrıca yazılmıştır: import edilirse
diske dosya yazan bir taslak denetimden geçirilir ve o dosyanın
oluşmadığı doğrulanır.

Denetim iki tür çıktı verir:
  sorunlar -> nesnel eksikler. Onayı ENGELLER.
  dikkat   -> dikkat çekilecek çağrılar (subprocess, eval, silme, ağ).
              ENGEL DEĞİLDİR; insan neye bakacağını bilsin diyedir.
"""

from __future__ import annotations

import ast
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from . import parametre as parametre_modulu

from .yardimci import json_ayikla as _json_ayikla
from .yardimci import kod_ayikla as _kodu_ayikla

logger = logging.getLogger("govde")

TASLAK_DIZINI = "taslak"

AD_DESENI = re.compile(r"^[\w\-]{1,64}$", re.UNICODE)
TETIK_AZAMI = 160
GEREKCE_ASGARI_KARAKTER = 12
GEREKCE_ASGARI_KELIME = 3

YASAKLI_MODULLER = (
    "core.session_memory",
    "core.persistent_memory",
    "core.pipeline",
    "core.io_interface",
    "core.config",
    "core.dispatcher",
    "core.model_client",
    "core.node_yazar",
)

AGIRLIK_RUBRIGI = """AĞIRLIK RUBRİĞİ — `agirlik` alanını buna göre belirle:

NESNEL (biri bile evetse doğrudan "agir", puanlamaya gerek yok):
  1) birden fazla dosyaya yazma var mı?
  2) birden fazla model çağrısı var mı?
  3) birbirine bağımlı birden fazla adım var mı?

SEZGİSEL (nesnel kriterlerin hiçbiri tetiklenmediyse; puan >= 2 ise "agir"):
  4) çalışma zamanı dallanması var mı?            (+1)
  5) kapsam girdiye göre büyüyebilir mi?          (+1)
  6) geri dönüşü zor bir yan etki riski var mı?   (+1)

`gerekce` alanına HANGİ kriterlerin tetiklendiğini yaz. Soyut ifade
("güvenli olsun", "emin olmak için") geçersizdir.

İLKE: Görevin bir kısmı model çağrısı olmadan (karşılaştırma, regex,
dosya/string işlemi) çözülebiliyorsa ÖNCE onu algoritmik yap; modele
yalnızca gerçekten gerekiyorsa (yargı, doğal dil değerlendirmesi)
başvur. Her şeyi tek bir modele_sor() çağrısına yıkmak, ucuz kontrolü
atlamak demektir.
"""

CIKTI_BICIMI = """ÇIKTI BİÇİMİ — yalnızca şu alanları taşıyan bir JSON döndür:

{"ad": "kisa_ad",
 "tetik_ifadesi": "... gerektiğinde.",
 "aciklama": "ne yaptığı, uzun açıklama",
 "agirlik": "hafif" veya "agir",
 "gerekce": "rubrikte hangi kriterin tetiklendiği",
 "tur": "plugin" veya "mod",
 "menu": "" veya ["Araçlar", "Yazar"],
 "etiket": "",
 "parametreler": {"alan": "alanın ne olduğu"},
 "ek_importlar": ["re", "json"],
 "calistir_kodu": "    def calistir(self, girdi, baglam) -> str:\\n        ..."}

calistir_kodu KURALLARI:
- Yalnızca metot: "    def calistir(self, girdi, baglam) -> str:" ile
  başlar, 4 boşluk girintilidir. class satırı, import satırı EKLEME.
- ek_importlar'a, calistir_kodu içinde kullandığın HER standart
  kütüphane modülünü yaz. Yazmadığın modül NameError verir.
- Node, Node'dan türer ve NodeHatasi kullanılabilir; bunlar şablonda
  zaten import edilir, ek_importlar'a yazma.

ARAYÜZ ALANLARI:
- "menu": bu Node arayüzde hangi menüde görünsün. SEÇENEKLER SABİTTİR,
  yenisini uydurma: "Programcı", "Ressam", "Yazar", "Araçlar".
  Kural: tek bir mesleğe hizmet ediyorsa o mesleğin menüsü; birden
  fazlasına hizmet ediyorsa birden fazla menü yazabilirsin (liste
  olarak); hiçbirine uymuyorsa BOŞ bırak — menüsüz Node da çalışır,
  Dispatcher onu sohbetten seçer.
  Her Node'un düğmesi olması gerekmez: satır sayan bir Node menüde yer
  kaplar, resim üreten bir Node yer hak eder. Bir "mod" menüye konamaz.
- "etiket": düğmede yazacak kısa metin. Boşsa `ad` kullanılır.

PARAMETRE TÜRLERİ: parametreler iki biçimde yazılabilir.
  Kısa:  {"metin": "özetlenecek metin"}                       -> metin kutusu
  Uzun:  {"resim": {"aciklama": "işlenecek resim", "tur": "dosya"}}
Türler: metin, uzunmetin, dosya, sayi, secim.
"secim" kullanıyorsan "secenekler" listesi zorunludur.
İsteğe bağlı alanlar: "zorunlu": false, "varsayilan": "512".
Node'a her zaman metin gelir; tür yalnızca arayüzün doğru alanı
çizmesi içindir.

Başka hiçbir şey yazma: açıklama yok, markdown kod bloğu yok.
"""

# Engellemez; yalnızca "buna bir bak" der.
DIKKAT_DESENLERI = (
    ("subprocess", "subprocess ile harici komut çalıştırıyor"),
    ("os.system", "os.system ile harici komut çalıştırıyor"),
    ("os.popen", "os.popen ile harici komut çalıştırıyor"),
    ("shutil.rmtree", "shutil.rmtree ile klasör siliyor"),
    ("os.remove", "os.remove ile dosya siliyor"),
    ("os.unlink", "os.unlink ile dosya siliyor"),
    ("eval", "eval kullanıyor"),
    ("exec", "exec kullanıyor"),
    ("__import__", "dinamik import yapıyor"),
    ("compile", "çalışma anında kod derliyor"),
    ("socket", "ağ soketi açıyor"),
    ("requests", "ağa istek atıyor"),
    ("urllib", "ağa istek atıyor"),
    ("httpx", "ağa istek atıyor"),
)


@dataclass
class Is:
    """Çözümlemede çıkan tek bir iş parçası."""

    ad: str = ""
    aciklama: str = ""
    mevcut: str = ""  # bu işi zaten karşılayan Node'un adı (varsa)

    @property
    def yazilacak(self) -> bool:
        return not self.mevcut


@dataclass
class Cozumleme:
    """Bir isteğin kaç ayrı işe bölündüğü."""

    isler: List[Is] = field(default_factory=list)
    gerekce: str = ""
    hata: str = ""

    @property
    def basarili(self) -> bool:
        return bool(self.isler) and not self.hata

    @property
    def eksikler(self) -> List[Is]:
        return [i for i in self.isler if i.yazilacak]


@dataclass
class Rapor:
    ad: str = ""
    tetik_ifadesi: str = ""
    yol: Optional[Path] = None
    sorunlar: List[str] = field(default_factory=list)
    dikkat: List[str] = field(default_factory=list)

    @property
    def gecerli(self) -> bool:
        return not self.sorunlar


# --------------------------------------------------------------------- #
# Statik denetim — hiçbir şey çalıştırılmaz
# --------------------------------------------------------------------- #


def statik_denetim(yol: Path) -> Rapor:
    """Bir taslak dosyasını AST üzerinden denetler. Kodu ÇALIŞTIRMAZ."""
    yol = Path(yol)
    rapor = Rapor(yol=yol)

    try:
        kaynak = yol.read_text(encoding="utf-8")
    except OSError as exc:
        rapor.sorunlar.append(f"dosya okunamadı: {exc}")
        return rapor

    try:
        agac = ast.parse(kaynak)
    except SyntaxError as exc:
        rapor.sorunlar.append(f"sözdizimi hatası (satır {exc.lineno}): {exc.msg}")
        return rapor

    _importlari_denetle(agac, rapor)
    _dikkat_topla(agac, rapor)

    sinif = _node_sinifi_bul(agac)
    if sinif is None:
        rapor.sorunlar.append("dosyada Node'dan türeyen bir sınıf yok")
        return rapor

    alanlar = _sinif_alanlari(sinif)
    rapor.ad = str(alanlar.get("ad") or "")
    rapor.tetik_ifadesi = str(alanlar.get("tetik_ifadesi") or "")

    _alanlari_denetle(sinif, alanlar, rapor)
    return rapor


def _node_sinifi_bul(agac: ast.Module) -> Optional[ast.ClassDef]:
    for dugum in agac.body:
        if not isinstance(dugum, ast.ClassDef):
            continue
        for taban in dugum.bases:
            adi = taban.attr if isinstance(taban, ast.Attribute) else getattr(taban, "id", "")
            if adi == "Node":
                return dugum
    return None


def _sinif_alanlari(sinif: ast.ClassDef) -> dict:
    """Sınıf gövdesindeki sabit atamaları toplar (yalnızca literaller)."""
    alanlar = {}
    for dugum in sinif.body:
        if not isinstance(dugum, ast.Assign) or len(dugum.targets) != 1:
            continue
        hedef = dugum.targets[0]
        if not isinstance(hedef, ast.Name):
            continue
        try:
            alanlar[hedef.id] = ast.literal_eval(dugum.value)
        except (ValueError, SyntaxError):
            alanlar[hedef.id] = None
    return alanlar


def _alanlari_denetle(sinif: ast.ClassDef, alanlar: dict, rapor: Rapor) -> None:
    ad = alanlar.get("ad")
    if not isinstance(ad, str) or not AD_DESENI.match(ad or ""):
        rapor.sorunlar.append("ad geçersiz (harf, rakam, alt çizgi, tire)")

    tetik = alanlar.get("tetik_ifadesi")
    if not isinstance(tetik, str) or not tetik.strip():
        rapor.sorunlar.append("tetik_ifadesi boş — Dispatcher bu Node'u seçemez")
    elif len(tetik) > TETIK_AZAMI:
        rapor.sorunlar.append(
            f"tetik_ifadesi çok uzun ({len(tetik)} karakter, en fazla {TETIK_AZAMI})"
        )

    agirlik = alanlar.get("agirlik")
    if agirlik not in ("hafif", "agir"):
        rapor.sorunlar.append(f"agirlik {agirlik!r} geçersiz — 'hafif' ya da 'agir'")

    gerekce = alanlar.get("gerekce")
    if not isinstance(gerekce, str) or not gerekce.strip():
        rapor.sorunlar.append("gerekce yok — her ağırlık ataması somut gerekçe taşımalı")
    elif (
        len(gerekce.strip()) < GEREKCE_ASGARI_KARAKTER
        or len(gerekce.split()) < GEREKCE_ASGARI_KELIME
    ):
        rapor.sorunlar.append(f"gerekce fazla kısa: {gerekce!r}")

    tur = alanlar.get("tur", "plugin")
    if tur not in ("plugin", "mod"):
        rapor.sorunlar.append(f"tur {tur!r} geçersiz — 'plugin' ya da 'mod'")

    params = alanlar.get("parametreler", {})
    rapor.sorunlar.extend(parametre_modulu.denetle(params))

    menu = alanlar.get("menu")
    rapor.sorunlar.extend(parametre_modulu.menuleri_denetle(menu))
    if parametre_modulu.menuleri_coz(menu) and tur == "mod":
        rapor.sorunlar.append("bir 'mod' menüye konamaz — tek başına çalışamaz")

    # S-05: ağırlık gerekçesi mekanizmayı ANMALI. Altı ay sonra biri
    # Node'un içindeki motoru değiştirirse, gerekçe okunduğu anda yalan
    # olduğu görülsün. Sezgisel kontrol -> uyarı, engel değil.
    gerekce_metni = str(alanlar.get("gerekce") or "").lower()
    if gerekce_metni and "model" not in gerekce_metni:
        kaynak = ""
        if rapor.yol is not None and Path(rapor.yol).is_file():
            kaynak = Path(rapor.yol).read_text(encoding="utf-8", errors="replace")
        if "modele_sor" in kaynak:
            rapor.dikkat.append(
                "modele_sor kullanıyor ama gerekçe model çağrısından "
                "bahsetmiyor — motor değişirse gerekçe yanıltıcı kalır"
            )

    if not any(
        isinstance(d, (ast.FunctionDef, ast.AsyncFunctionDef)) and d.name == "calistir"
        for d in sinif.body
    ):
        rapor.sorunlar.append("calistir() tanımlanmamış")


def _importlari_denetle(agac: ast.Module, rapor: Rapor) -> None:
    for dugum in ast.walk(agac):
        adlar = []
        if isinstance(dugum, ast.Import):
            adlar = [a.name for a in dugum.names]
        elif isinstance(dugum, ast.ImportFrom):
            adlar = [dugum.module or ""]
        for ad in adlar:
            if ad.startswith("nodes."):
                rapor.sorunlar.append(
                    f"başka bir Node import edilmiş ({ad}) — Node'lar birbirini tanımaz"
                )
            if any(ad.startswith(y) for y in YASAKLI_MODULLER):
                rapor.sorunlar.append(f"gövdenin iç yapısı import edilmiş ({ad})")


def _dikkat_topla(agac: ast.Module, rapor: Rapor) -> None:
    kullanilan = set()
    for dugum in ast.walk(agac):
        if isinstance(dugum, ast.Import):
            kullanilan.update(a.name.split(".")[0] for a in dugum.names)
        elif isinstance(dugum, ast.ImportFrom):
            kullanilan.add((dugum.module or "").split(".")[0])
        elif isinstance(dugum, ast.Name):
            kullanilan.add(dugum.id)
        elif isinstance(dugum, ast.Attribute):
            kullanilan.add(dugum.attr)
            if isinstance(dugum.value, ast.Name):
                kullanilan.add(f"{dugum.value.id}.{dugum.attr}")

    for desen, aciklama in DIKKAT_DESENLERI:
        taban = desen.split(".")[0]
        if desen in kullanilan or (desen == taban and taban in kullanilan):
            if aciklama not in rapor.dikkat:
                rapor.dikkat.append(aciklama)


# --------------------------------------------------------------------- #
# Yazar
# --------------------------------------------------------------------- #


class NodeYazar:
    def __init__(
        self,
        nodes_kok: Path,
        model_client,
        dogrudan: bool = False,
        kurallar_yolu: Optional[Path] = None,
        ek_dizinler: Optional[List[Path]] = None,
    ):
        self.nodes_kok = Path(nodes_kok)
        # Var olan Node'lar iki yerde durabilir (gelen kutusu + kurulu).
        # Yazar ikisini de bilmezse, kurulu bir Node'u "yok" sanıp
        # aynısını bir daha yazdırır.
        self.ek_dizinler = [Path(d) for d in (ek_dizinler or [])]
        self.model_client = model_client
        # Kurallar tek yerde durur: NODE_YAZMA.md. Hem /node yaz bunu
        # modele verir, hem de kullanıcı aynı dosyayı başka bir sohbete
        # yapıştırıp Node yazdırabilir. İki ayrı kural metni tutmak,
        # ikisinin zamanla birbirinden kopması demekti.
        self.kurallar_yolu = Path(kurallar_yolu) if kurallar_yolu else None
        # dogrudan=True: taslak kapısı yok, dosya doğrudan nodes/ altına
        # yazılır ve bir sonraki açılışta import edilir. Kullanıcının
        # bilinçli tercihi (bkz. kararlar.md 28.5'in gözden geçirilmesi).
        self.dogrudan = dogrudan

    @property
    def taslak_dizini(self) -> Path:
        return self.nodes_kok / TASLAK_DIZINI

    # ------------------------------------------------------------------ #

    def cozumle(self, istek: str) -> Cozumleme:
        """
        Yazmadan ÖNCE: bu istek kaç ayrı iş? Hangileri zaten var?

        Node'un tek iş yapması kuralı, biçimsel denetimle yakalanamaz —
        dört işi birden yapan bir Node da sözdizimsel olarak kusursuz
        olabilir. Bu yüzden bölme kararı yazımdan önce, ayrı bir adımda
        ve ağır modelle verilir (Bölüm 15.1).
        """
        mevcutlar = self._mevcut_ozet()
        prompt = _COZUMLEME_PROMPT.format(istek=istek, mevcutlar=mevcutlar)
        try:
            ham = self.model_client.decide(prompt, agirlik="agir")
        except Exception as exc:  # noqa: BLE001
            return Cozumleme(hata=f"çözümleme yapılamadı: {exc}")

        veri = _json_ayikla(ham)
        if not isinstance(veri, dict) or not isinstance(veri.get("isler"), list):
            return Cozumleme(hata="model geçerli bir çözümleme döndürmedi")

        isler = []
        for madde in veri["isler"]:
            if not isinstance(madde, dict):
                continue
            mevcut = str(madde.get("mevcut") or "").strip()
            # Model var olmayan bir Node'u "zaten var" diye gösterebilir.
            if mevcut and mevcut not in self._mevcut_adlar():
                mevcut = ""
            isler.append(
                Is(
                    ad=str(madde.get("ad", "")).strip(),
                    aciklama=str(madde.get("aciklama", "")).strip(),
                    mevcut=mevcut,
                )
            )
        isler = [i for i in isler if i.ad or i.aciklama]
        if not isler:
            return Cozumleme(hata="çözümlemede iş bulunamadı")
        return Cozumleme(isler=isler, gerekce=str(veri.get("gerekce", "")))

    def _tum_dizinler(self) -> List[Path]:
        return [self.nodes_kok] + self.ek_dizinler

    def _mevcut_ozet(self) -> str:
        satirlar = []
        for dizin in self._tum_dizinler():
            if not dizin.is_dir():
                continue
            for yol in sorted(dizin.glob("*.py")):
                if yol.name.startswith("_"):
                    continue
                rapor = statik_denetim(yol)
                if rapor.ad:
                    satirlar.append(f"- {rapor.ad}: {rapor.tetik_ifadesi}")
        return "\n".join(satirlar) if satirlar else "(hiç Node yok)"

    def yaz(self, istek: str) -> Rapor:
        """
        Ağır modele Node yazdırır ve denetler.

        ÜRETİM ŞABLONLUDUR: model dosyanın tamamını yazmaz, bir JSON
        tasarım döndürür (alanlar + yalnızca `calistir` gövdesi). Dosyayı
        gövde kurar. Böylece sınıf çatısı, sözleşme import'u ve alan
        biçimlendirmesi HER ZAMAN doğrudur — zayıf yerel modellerde en
        sık kırılan yer burasıydı.

        Model JSON yerine düz kod döndürürse (olur), o hal de kabul
        edilir; yazım tamamen durmaz.

        dogrudan=False -> nodes/taslak/ altına (onay gerekir)
        dogrudan=True  -> nodes/ altına (bir sonraki açılışta yüklenir)

        Her iki kipte de statik denetim çalışır; denetim kodu ÇALIŞTIRMAZ.
        """
        onceki_adlar = set(self._mevcut_adlar())
        tasarim, ham = self.tasarim_iste(istek)
        return self.dosyaya_kur(tasarim, ham, onceki_adlar)

    def tasarim_iste(self, istek: str, ek_yonerge: str = ""):
        """
        Ağır modelden JSON tasarım ister. Dosya YAZMAZ — araya bağımlılık
        kontrolü girebilsin diye (denetim bulgusu S-01).
        Dönen: (tasarim sözlüğü ya da None, modelin ham çıktısı)
        """
        prompt = self._yazim_promptu(istek)
        if ek_yonerge:
            prompt += "\n\nEK YÖNERGE (önceki deneme başarısız oldu):\n" + ek_yonerge
        ham = self.model_client.send(
            [{"role": "user", "content": prompt}], agirlik="agir"
        )
        return _json_ayikla(ham), ham

    def dosyaya_kur(self, tasarim, ham: str, onceki_adlar=None) -> Rapor:
        """Tasarımı denetler, dosyayı şablondan kurar, statik denetimden geçirir."""
        onceki_adlar = set(onceki_adlar if onceki_adlar is not None
                           else self._mevcut_adlar())
        sorunlar: List[str] = []
        if isinstance(tasarim, dict) and tasarim.get("calistir_kodu"):
            sorunlar = _tasarimi_dogrula(tasarim, onceki_adlar)
            kod = _dosya_kur(tasarim) if not sorunlar else ""
            if not kod:
                # Tasarım kusurlu: yine de bir dosya bırakılır ki insan
                # bakıp düzeltebilsin. Sadece hata fırlatmak, elinde
                # inceleyecek bir şey bırakmamak demekti.
                kod = _dosya_kur(tasarim, gevsek=True)
        else:
            kod = _kodu_ayikla(ham)

        if not kod.strip():
            return Rapor(sorunlar=["model kullanılabilir bir çıktı döndürmedi"])

        hedef_dizin = self.nodes_kok if self.dogrudan else self.taslak_dizini
        hedef_dizin.mkdir(parents=True, exist_ok=True)
        ad = _koddan_ad(kod) or "isimsiz_taslak"
        yol = hedef_dizin / f"{ad}.py"
        if yol.exists():
            sayac = 2
            while (hedef_dizin / f"{ad}_{sayac}.py").exists():
                sayac += 1
            yol = hedef_dizin / f"{ad}_{sayac}.py"
        yol.write_text(kod, encoding="utf-8")

        rapor = statik_denetim(yol)
        if not rapor.ad:
            rapor.ad = ad
        # Tasarım denetimi ile statik denetim aynı kuralı iki kez
        # yakalayabilir; kullanıcıya iki kez gösterme.
        birlesik = sorunlar + [s for s in rapor.sorunlar if s not in sorunlar]
        rapor.sorunlar = _benzersiz(birlesik)
        if rapor.ad in onceki_adlar and not any(
            "zaten" in s for s in rapor.sorunlar
        ):
            rapor.sorunlar.append(
                f"'{rapor.ad}' adında bir Node zaten var — bu dosya "
                "yüklenmeyecek. Adı değiştirin ya da eskisini kaldırın."
            )

        if not rapor.gecerli:
            self._rapor_dosyasi_yaz(yol, rapor)

        logger.info(
            "Node yazıldı: %s (denetim: %s)",
            yol,
            "geçti" if rapor.gecerli else "geçmedi",
        )
        return rapor

    def _yazim_promptu(self, istek: str) -> str:
        """
        Kurallar NODE_YAZMA.md'den gelir; çıktı biçimi ve ağırlık rubriği
        burada, prompt'a gömülü durur.
        """
        benzer = self._benzer_node(istek)
        benzer_notu = (
            f"\nDikkat: '{benzer}' adlı Node bu göreve benziyor. Aynı işi "
            "tekrar yazma; farkı net değilse yazma.\n"
            if benzer
            else ""
        )
        kurallar = self._kurallar()
        kurallar_blogu = (
            f"=== KURALLAR ===\n{kurallar}\n=== KURALLAR SONU ===\n\n"
            if kurallar.strip()
            else ""
        )
        return (
            "Bir Node tasarla.\n\n"
            + kurallar_blogu
            + AGIRLIK_RUBRIGI
            + "\n"
            + CIKTI_BICIMI
            + f"\nZaten kullanılan adlar (KULLANMA): "
            f"{', '.join(sorted(self._mevcut_adlar())) or '(yok)'}\n"
            + benzer_notu
            + f"\nGÖREV:\n{istek}\n"
        )

    def _benzer_node(self, istek: str) -> str:
        """
        Ucuz kelime örtüşmesi: aynı işi yapan bir Node zaten varsa
        modele söylenir. Model çağrısı yok.
        """
        istek_kelimeler = {k for k in re.split(r"\W+", istek.lower()) if len(k) > 3}
        en_iyi, en_iyi_skor = "", 0
        for dizin in self._tum_dizinler():
            if not dizin.is_dir():
                continue
            for yol in dizin.glob("*.py"):
                if yol.name.startswith("_"):
                    continue
                r = statik_denetim(yol)
                if not r.ad:
                    continue
                havuz = {
                    k
                    for k in re.split(r"\W+", f"{r.ad} {r.tetik_ifadesi}".lower())
                    if len(k) > 3
                }
                skor = len(istek_kelimeler & havuz)
                if skor > en_iyi_skor:
                    en_iyi, en_iyi_skor = r.ad, skor
        return en_iyi if en_iyi_skor >= 2 else ""

    @staticmethod
    def _rapor_dosyasi_yaz(yol: Path, rapor: Rapor) -> None:
        """
        Denetimden geçmeyen dosyanın yanına sebebini yazar. Terminale
        basılan bir hata kapanınca kaybolur; dosya kalır.
        """
        satirlar = [f"# Denetimden geçmedi: {yol.name}", ""]
        satirlar += [f"- {s}" for s in rapor.sorunlar]
        if rapor.dikkat:
            satirlar += ["", "## Dikkat (engel değil)"]
            satirlar += [f"- {d}" for d in rapor.dikkat]
        try:
            yol.with_suffix(".rapor.md").write_text(
                "\n".join(satirlar) + "\n", encoding="utf-8"
            )
        except OSError as exc:  # pragma: no cover
            logger.warning("Rapor dosyası yazılamadı: %s", exc)

    def _kurallar(self) -> str:
        """NODE_YAZMA.md'yi okur. Yoksa gömülü özet kullanılır."""
        if self.kurallar_yolu and self.kurallar_yolu.is_file():
            try:
                return self.kurallar_yolu.read_text(encoding="utf-8")
            except OSError as exc:
                logger.warning("Kural dosyası okunamadı (%s): %s", self.kurallar_yolu, exc)
        return ""

    def taslaklar(self) -> List[Rapor]:
        if not self.taslak_dizini.is_dir():
            return []
        raporlar = []
        for dosya in sorted(self.taslak_dizini.glob("*.py")):
            rapor = statik_denetim(dosya)
            if not rapor.ad:
                rapor.ad = dosya.stem
            raporlar.append(rapor)
        return raporlar

    def onayla(self, ad: str) -> Path:
        yol = self._taslak_yolu(ad)
        if yol is None:
            raise ValueError(f"'{ad}' taslağı yok.")

        rapor = statik_denetim(yol)
        if not rapor.gecerli:
            raise ValueError(
                "Taslak denetimden geçmedi: " + "; ".join(rapor.sorunlar)
            )

        hedef = self.nodes_kok / f"{rapor.ad or ad}.py"
        if hedef.exists():
            raise ValueError(f"'{hedef.name}' zaten var.")

        self.nodes_kok.mkdir(parents=True, exist_ok=True)
        yol.replace(hedef)
        logger.info("Node taslağı onaylandı: %s", hedef)
        return hedef

    def sil(self, ad: str) -> bool:
        yol = self._taslak_yolu(ad)
        if yol is None:
            return False
        yol.unlink()
        return True

    # ------------------------------------------------------------------ #

    def _taslak_yolu(self, ad: str) -> Optional[Path]:
        if not ad:
            return None
        dogrudan = self.taslak_dizini / f"{ad}.py"
        if dogrudan.is_file():
            return dogrudan
        for dosya in self.taslak_dizini.glob("*.py"):
            if _koddan_ad(dosya.read_text(encoding="utf-8", errors="replace")) == ad:
                return dosya
        return None

    def _mevcut_adlar(self) -> List[str]:
        adlar: List[str] = []
        for dizin in self._tum_dizinler():
            if not dizin.is_dir():
                continue
            for yol in dizin.glob("*.py"):
                if yol.name.startswith("_"):
                    continue
                adlar.append(statik_denetim(yol).ad or yol.stem)
        adlar += [r.ad for r in self.taslaklar() if r.ad]
        return sorted(set(a for a in adlar if a))


# --------------------------------------------------------------------- #


def _koddan_ad(kod: str) -> str:
    try:
        agac = ast.parse(kod)
    except SyntaxError:
        return ""
    sinif = _node_sinifi_bul(agac)
    if sinif is None:
        return ""
    ad = _sinif_alanlari(sinif).get("ad")
    return ad if isinstance(ad, str) and AD_DESENI.match(ad) else ""


def _tasarimi_dogrula(tasarim: dict, mevcut_adlar: set) -> List[str]:
    """
    Dosya kurulmadan ÖNCE tasarımı denetler. Buradaki her madde, aksi
    halde bozuk bir dosya üretecek olan bir eksiktir.
    """
    sorunlar: List[str] = []

    for alan in ("ad", "tetik_ifadesi", "aciklama", "agirlik", "gerekce",
                 "parametreler", "calistir_kodu"):
        if not tasarim.get(alan) and alan != "parametreler":
            sorunlar.append(f"tasarımda '{alan}' eksik")

    ad = str(tasarim.get("ad") or "")
    if ad and not AD_DESENI.match(ad):
        sorunlar.append(f"ad geçersiz: {ad!r}")
    if ad and ad in mevcut_adlar:
        sorunlar.append(f"'{ad}' adında bir Node zaten var")

    if tasarim.get("agirlik") not in ("hafif", "agir"):
        sorunlar.append("agirlik 'hafif' ya da 'agir' olmalı")

    if tasarim.get("tur", "plugin") not in ("plugin", "mod"):
        sorunlar.append("tur 'plugin' ya da 'mod' olmalı")

    sorunlar.extend(parametre_modulu.menuleri_denetle(tasarim.get("menu")))
    if parametre_modulu.menuleri_coz(tasarim.get("menu")) and tasarim.get("tur") == "mod":
        sorunlar.append("bir 'mod' menüye konamaz — tek başına çalışamaz")

    gerekce = str(tasarim.get("gerekce") or "")
    if gerekce and (
        len(gerekce.strip()) < GEREKCE_ASGARI_KARAKTER
        or len(gerekce.split()) < GEREKCE_ASGARI_KELIME
    ):
        sorunlar.append(f"gerekce fazla kısa: {gerekce!r}")

    sorunlar.extend(parametre_modulu.denetle(tasarim.get("parametreler")))

    ek = tasarim.get("ek_importlar", [])
    if ek is not None and not isinstance(ek, list):
        sorunlar.append("ek_importlar bir liste olmalı (boşsa [])")

    kod = str(tasarim.get("calistir_kodu") or "")
    if kod:
        try:
            # Sınıf çatısına oturtup sözdizimini kontrol et — böylece
            # yanlış girinti de yakalanır.
            ast.parse("class _T:\n" + kod)
        except SyntaxError as exc:
            sorunlar.append(f"calistir_kodu geçersiz Python: {exc.msg}")
        if "def calistir" not in kod:
            sorunlar.append("calistir_kodu bir calistir metodu içermiyor")

    return sorunlar


def _dosya_kur(tasarim: dict, gevsek: bool = False) -> str:
    """
    Dosyayı ŞABLONDAN kurar. Sınıf çatısı, sözleşme import'u ve alan
    biçimlendirmesi burada garanti doğrudur; model yalnızca metot
    gövdesini yazar.
    """
    ad = str(tasarim.get("ad") or "isimsiz_node")
    sinif = "".join(p.capitalize() for p in re.split(r"[_\-]+", ad) if p) or "IsimsizNode"

    ek = tasarim.get("ek_importlar") or []
    if not isinstance(ek, list):
        ek = []
    importlar = "".join(f"import {m}\n" for m in ek if isinstance(m, str) and m.isidentifier())

    params = tasarim.get("parametreler")
    if not isinstance(params, dict):
        params = {}

    kod = str(tasarim.get("calistir_kodu") or "")
    if gevsek and not _kod_parse_ediliyor(kod):
        # Kusurlu tasarımda bile dosya OKUNABİLİR kalmalı: alanlar
        # görünsün, insan bakıp düzeltebilsin. Bozuk gövde yerine
        # iskele konur, asıl kod yorum olarak saklanır.
        ham = kod.rstrip()
        yorum = "\n".join("    # " + satir for satir in ham.splitlines()) if ham else ""
        kod = (
            "    def calistir(self, girdi, baglam) -> str:\n"
            '        raise NodeHatasi("bu Node tamamlanmadı — üretilen kod bozuktu")\n'
            + (("\n    # --- modelin ürettiği ham kod ---\n" + yorum + "\n") if yorum else "")
        )

    satirlar = [
        f'"""{tasarim.get("aciklama") or ad}"""',
        "",
    ]
    if importlar:
        satirlar.append(importlar.rstrip("\n"))
        satirlar.append("")
    satirlar += [
        "from core.node import Node, NodeHatasi",
        "",
        "",
        f"class {sinif}(Node):",
        f"    ad = {ad!r}",
        f"    tetik_ifadesi = {str(tasarim.get('tetik_ifadesi') or '')!r}",
        f"    aciklama = {str(tasarim.get('aciklama') or '')!r}",
        f"    agirlik = {str(tasarim.get('agirlik') or 'hafif')!r}",
        f"    gerekce = {str(tasarim.get('gerekce') or '')!r}",
        f"    tur = {str(tasarim.get('tur') or 'plugin')!r}",
    ]
    menuler = parametre_modulu.menuleri_coz(tasarim.get("menu"))
    if menuler:
        satirlar.append(
            f"    menu = {(menuler[0] if len(menuler) == 1 else menuler)!r}"
        )
        etiket = str(tasarim.get("etiket") or "").strip()
        if etiket:
            satirlar.append(f"    etiket = {etiket!r}")
    satirlar += [
        f"    parametreler = {params!r}",
        "",
        kod.rstrip() if kod.strip() else "    pass",
        "",
    ]
    return "\n".join(satirlar)


def _benzersiz(sorunlar: List[str]) -> List[str]:
    """Aynı kuralı iki katman yakalayınca tekrar etmesin."""
    gorulen, sonuc = set(), []
    for s in sorunlar:
        anahtar = s.split("—")[0].strip().lower()
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        sonuc.append(s)
    return sonuc


def _kod_parse_ediliyor(kod: str) -> bool:
    if "def calistir" not in (kod or ""):
        return False
    try:
        ast.parse("class _T:\n" + kod)
        return True
    except SyntaxError:
        return False






def _prompt(istek: str, mevcut_adlar: List[str], kurallar: str = "") -> str:
    alinmis = ", ".join(mevcut_adlar) if mevcut_adlar else "(yok)"
    if kurallar.strip():
        return (
            "Aşağıdaki kurallara birebir uyan bir Node yaz.\n\n"
            "=== KURALLAR ===\n"
            f"{kurallar}\n"
            "=== KURALLAR SONU ===\n\n"
            f"Zaten kullanılan Node adları (bunları KULLANMA): {alinmis}\n\n"
            f"İSTENEN NODE:\n{istek}\n\n"
            "ÇIKTI: yalnızca Python kaynak kodu. Açıklama yazma, markdown "
            "kod bloğu kullanma, başına sonuna hiçbir şey ekleme."
        )
    return _GOMULU_PROMPT.format(alinmis=alinmis, istek=istek)


_GOMULU_PROMPT = """Gövde adlı bir sistem için bir Node yaz.

Node: belirli bir işi yapan, küçük ve bağımsız bir kod parçası. Girdi
alır, iş yapar, çıktı üretir. Bir görevi başlatır ve BİTİRİR.

ZORUNLU BİÇİM:

from core.node import Node, NodeHatasi

class SinifAdi(Node):
    ad = "kisa_ad"
    tetik_ifadesi = "... gerektiğinde."
    aciklama = "Ne yaptığı, uzun açıklama."
    agirlik = "hafif"
    gerekce = "ağırlığın somut gerekçesi"
    parametreler = {{"alan": "alanın ne olduğu"}}

    def calistir(self, girdi, baglam) -> str:
        ...

KURALLAR:
- `ad`: harf/rakam/alt çizgi, en fazla 64 karakter. Zaten kullanılanlar
  (KULLANMA): {alinmis}
- `tetik_ifadesi`: TEK cümle, en fazla 160 karakter.
- `agirlik`: "hafif" ya da "agir".
- `gerekce`: SOMUT, en az 3 kelime. "güvenli olsun" gibi ifadeler geçersiz.
- `calistir` her yoldan `str` döndürür.
- Model yalnızca `baglam.modele_sor(prompt)` ile çağrılır.
- Hata: `raise NodeHatasi("anlamlı mesaj")`.
- Başka Node ya da gövde iç modülü import etme. print()/input() kullanma.

İSTENEN NODE:
{istek}

ÇIKTI: yalnızca Python kaynak kodu."""


_COZUMLEME_PROMPT = """Bir kullanıcı isteğini, birbirinden bağımsız işlere ayır.

Kural: bir Node TEK bir iş yapar. Bir iş, tek başına istenebilen ve
gerekirse başka bir uygulamayla değiştirilebilen adımdır.

Ayırma ölçütü — her aday iş için sor:
  1. Bu adımı tek başına isteyebilir miyim?
  2. Bu adımı bir gün başka bir uygulamayla değiştirmek isteyebilir miyim?
İkisine de evet ise ayrı bir iştir.

Adlandırma: iş adı NE YAPTIĞINI söylesin, NEYLE yaptığını değil.
İyi: resim_metne, metin_ozetle. Kötü: tesseract_ocr, gpt_ozet.

Zaten var olan Node'lar:
{mevcutlar}

Bir iş bunlardan biriyle karşılanıyorsa "mevcut" alanına o Node'un adını
yaz; karşılanmıyorsa "mevcut" boş kalsın.

Kullanıcı isteği:
{istek}

Yalnızca şu biçimde JSON döndür, başka hiçbir şey yazma:
{{"isler": [{{"ad": "kisa_ad", "aciklama": "tek cümle ne yaptığı", "mevcut": ""}}], "gerekce": "kısa açıklama"}}"""
