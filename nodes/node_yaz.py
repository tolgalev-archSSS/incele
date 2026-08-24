# nodes/node_yaz.py
#
# Tasarım kaynağı: kararlar.md Bölüm 26.2 — otomatik üretilen kod
# doğrudan nodes/'a yazılmaz, önce nodes/_taslak/'a yazılır. Nihai
# taşımayı node_incele.py yapar (Bölüm 26.3'teki zincir).

import ast
import json
import os
from pathlib import Path
import tempfile

from core.node import Node, NodeGirdi, NodeBaglam, NodeHatasi


# Taslak klasörü gövdenin KÖKÜNE göre çözülür. Özgün sürüm
# os.path.join("nodes", "_taslak") kullanıyordu; başka bir dizinden
# çalıştırınca sessizce yanlış yere yazıyordu (gövdede aynı hatayı
# hafıza dizininde bulup düzeltmiştik).
GOVDE_KOK = Path(__file__).resolve().parent.parent
TASLAK_KOK = str(GOVDE_KOK / "nodes" / "_taslak")

# kararlar.md Bölüm C — Node ağırlığını puanlayan kural seti. Bu metin
# modele gömülü prompt olarak veriliyor, insan tarafında da aynı kural
# geçerli (Bölüm 11.9).
KURAL_SETI_PROMPTU = """
Yeni Node'un agirlik alanını şu rubrikle belirle:
NESNEL (biri bile evetse direkt 'agir', puanlamaya gerek yok):
  1) birden fazla dosyaya yazma var mı?
  2) birden fazla model çağrısı var mı?
  3) birbirine bağımlı birden fazla adım var mı?
SEZGİSEL (nesnel kriterlerin hiçbiri tetiklenmediyse uygulanır — puan >= 2 ise 'agir', değilse 'hafif'):
  4) çalışma zamanı dallanması var mı? (+1)
  5) kapsam girdiye göre büyüyebilir mi? (+1)
  6) geri dönüşü zor bir yan etki riski var mı? (+1)
gerekce alanına HANGİ kriterlerin tetiklendiğini yaz, soyut ifade kullanma.
calistir_kodu SADECE 'def calistir(self, girdi, baglam):' ile başlayan,
4 boşluk girintili method gövdesi olsun — class satırı, import satırı
EKLEME, onlar ayrı alanlarda isteniyor.
ek_importlar alanına calistir_kodu içinde kullanacağın HER stdlib
modülünü yaz (örn. ["os", "re", "json"]) — kullanıp da burada
yazmadığın modül NameError'a yol açar.
İLKE: Eğer görevin bir kısmı model çağrısı olmadan (karşılaştırma,
regex, dosya/string işlemi ile) çözülebiliyorsa, ÖNCE onu algoritmik
yap; modele yalnızca gerçekten gerekiyorsa (yargı, doğal dil
değerlendirmesi) başvur. Her şeyi tek bir modele_sor() çağrısına
yıkmak yanlıştır, ucuz kontrolü atlamak demektir.
"""


class NodeYaz(Node):
    ad = "node_yaz"
    tetik_ifadesi = (
        "Yeni bir görev için Node yazmak, hazırlamak ve nodes/ "
        "klasörüne yerleştirmek gerektiğinde."
    )
    aciklama = (
        "Verilen görev tanımını ağır modele, ağırlık kural setiyle "
        "birlikte verir; tam bir Node dosyası (kod dahil) ürettirir, "
        "doğrular, isim çakışmasına bakar, atomik olarak "
        "nodes/_taslak/ altına yazar. Nihai onay node_incele'nindir."
    )
    agirlik = "agir"
    gerekce = (
        "2 model çağrısı (tasarım + çakışma değerlendirmesi), isim "
        "çakışması kontrolü dallanma sayılır, üretilen dosya kalıcı "
        "etki — tek adımda bitmiyor"
    )
    menu = "Programcı"
    etiket = "Node Yaz (deneysel)"

    parametreler = {
        "gorev_tanimi": "yazılacak Node'un ne yapacağının açıklaması",
        "onerilen_ad": "opsiyonel — Node için önerilen dosya/sınıf adı",
    }

    def calistir(self, girdi: NodeGirdi, baglam: NodeBaglam) -> str:
        gorev = girdi.parametre("gorev_tanimi")

        # 1. adım: hem kayıtlı Node'ları (var_olan_nodelar — Bölüm D.2'de
        # açılan dar, salt-okunur yetki) hem de bekleyen taslakları tara.
        # Özgün sürüm baglam.var_olan_nodelar() çağırıyordu; bizim
        # NodeBaglam'da böyle bir yetki yok (kasıtlı olarak dar tutuldu).
        # Aynı bilgi klasörleri okuyarak elde edilir — Node'un gövdenin
        # iç yapısına erişmesine gerek kalmaz.
        var_olanlar = self._kurulu_adlari()
        taslak_adlari = self._taslak_adlarini_listele()
        benzer = self._benzerlik_kontrolu(gorev, var_olanlar)

        # 2. adım: tam Node tasarımı iste
        prompt = (
            KURAL_SETI_PROMPTU
            + f"\nGörev: {gorev}\n"
            + f"Var olan benzer Node'lar (varsa dikkate al, çakışma yaratma): {benzer}\n"
            + "JSON döndür: {ad, tetik_ifadesi, aciklama, agirlik, gerekce, "
              "parametreler, ek_importlar, calistir_kodu}"
        )
        tasarim = self._json_ayikla(baglam.modele_sor(prompt))

        # 3. adım: doğrulama — sözdizimi + zorunlu alanlar + isim çakışması
        self._dogrula(tasarim, var_olanlar, taslak_adlari)

        # 4. adım: atomik yazma — nodes/ DEĞİL, nodes/_taslak/
        yol = self._taslak_yaz(tasarim)
        return (
            f"Taslak hazır: {yol}\n"
            "node_incele bu taslağı değerlendirecek. Onaylanırsa nodes/'a "
            "taşınır; ardından `/node` ile görünür hale gelir."
        )

    # -- doğrulama ---------------------------------------------------

    def _dogrula(self, tasarim: dict, var_olanlar: list, taslak_adlari: list) -> None:
        for alan in ("ad", "tetik_ifadesi", "aciklama", "agirlik", "gerekce",
                     "parametreler", "ek_importlar", "calistir_kodu"):
            if alan not in tasarim or (not tasarim[alan] and alan != "ek_importlar"):
                raise NodeHatasi(f"üretilen tasarımda '{alan}' eksik")
        if not isinstance(tasarim["ek_importlar"], list):
            raise NodeHatasi("ek_importlar bir liste olmalı (boşsa [])")
        IZIN_VERILEN_MODULLER = {"os", "re", "json", "tempfile", "datetime", "ast"}
        izinsiz = set(tasarim["ek_importlar"]) - IZIN_VERILEN_MODULLER
        if izinsiz:
            raise NodeHatasi(f"izin verilmeyen modül istendi: {izinsiz}")
        if tasarim["agirlik"] not in ("hafif", "agir"):
            raise NodeHatasi("agirlik 'hafif' ya da 'agir' olmalı")
        if len(tasarim["gerekce"].split()) < 3:
            # Aynı objektif kural burada da uygulanıyor (Bölüm 11.4/23.4)
            raise NodeHatasi("gerekçe fazla kısa — Node zaten reddedilecekti")
        kayitli_adlar = [ad for ad, _ in var_olanlar]
        if tasarim["ad"] in kayitli_adlar:
            raise NodeHatasi(f"'{tasarim['ad']}' adında kayıtlı bir Node zaten var")
        if tasarim["ad"] in taslak_adlari:
            raise NodeHatasi(f"'{tasarim['ad']}' adında bekleyen bir taslak zaten var")
        try:
            ast.parse("class _T:\n" + tasarim["calistir_kodu"])
        except SyntaxError as e:
            raise NodeHatasi(f"üretilen kod geçersiz Python: {e}") from e

    # -- yardımcılar ---------------------------------------------------

    def _kurulu_adlari(self) -> list:
        """
        Kurulu ve bekleyen Node'lar: (ad, tetik_ifadesi) çiftleri.

        Dosyalar AST ile okunur, import EDİLMEZ: bir Node'un başka
        Node'ların kodunu çalıştırması kabul edilemez.
        """
        import ast

        sonuc = []
        gorulen = set()
        for klasor in ("nodes", "nodes_kurulu"):
            dizin = GOVDE_KOK / klasor
            if not dizin.is_dir():
                continue
            for yol in sorted(dizin.glob("*.py")):
                if yol.name.startswith("_"):
                    continue
                ad, tetik = yol.stem, ""
                try:
                    agac = ast.parse(yol.read_text(encoding="utf-8"))
                except (OSError, SyntaxError):
                    continue
                for dugum in ast.walk(agac):
                    if not isinstance(dugum, ast.Assign) or len(dugum.targets) != 1:
                        continue
                    hedef = dugum.targets[0]
                    if not isinstance(hedef, ast.Name):
                        continue
                    try:
                        deger = ast.literal_eval(dugum.value)
                    except (ValueError, SyntaxError):
                        continue
                    if hedef.id == "ad" and isinstance(deger, str):
                        ad = deger
                    elif hedef.id == "tetik_ifadesi" and isinstance(deger, str):
                        tetik = deger
                if ad not in gorulen:
                    gorulen.add(ad)
                    sonuc.append((ad, tetik))
        return sonuc

    def _taslak_adlarini_listele(self) -> list:
        if not os.path.isdir(TASLAK_KOK):
            return []
        return [
            f[:-3] for f in os.listdir(TASLAK_KOK)
            if f.endswith(".py") and not f.startswith("_")
        ]

    def _benzerlik_kontrolu(self, gorev: str, var_olanlar: list) -> str:
        gorev_kelimeler = set(gorev.lower().split())
        en_iyi, en_iyi_skor = None, 0
        for ad, tetik in var_olanlar:
            tetik_kelimeler = set(tetik.lower().split())
            ortak = len(gorev_kelimeler & tetik_kelimeler)
            if ortak > en_iyi_skor:
                en_iyi, en_iyi_skor = ad, ortak
        return en_iyi if en_iyi_skor >= 2 else "yok"

    def _json_ayikla(self, metin: str) -> dict:
        try:
            return json.loads(metin)
        except json.JSONDecodeError as e:
            raise NodeHatasi(f"model geçerli JSON döndürmedi: {e}") from e

    def _taslak_yaz(self, tasarim: dict) -> str:
        os.makedirs(TASLAK_KOK, exist_ok=True)
        yol = os.path.join(TASLAK_KOK, tasarim["ad"] + ".py")
        kaynak = self._dosya_kaynagi_olustur(tasarim)
        self._atomik_yaz(yol, kaynak)
        return yol

    def _dosya_kaynagi_olustur(self, tasarim: dict) -> str:
        sinif_adi = "".join(p.capitalize() for p in tasarim["ad"].split("_"))
        parametreler_satiri = json.dumps(tasarim["parametreler"], ensure_ascii=False)
        importlar = "".join(f"import {m}\n" for m in tasarim["ek_importlar"])
        # calistir_kodu modelin ürettiği metot gövdesi (girinti dahil
        # modelden istenir); burada sınıf çatısına yerleştiriliyor.
        return (
            f"# nodes/_taslak/{tasarim['ad']}.py — node_yaz tarafından üretildi, "
            f"node_incele onayı BEKLİYOR\n"
            f"{importlar}"
            f"from core.node import Node, NodeGirdi, NodeBaglam, NodeHatasi\n\n"
            f"class {sinif_adi}(Node):\n"
            f"    ad = {tasarim['ad']!r}\n"
            f"    tetik_ifadesi = {tasarim['tetik_ifadesi']!r}\n"
            f"    aciklama = {tasarim['aciklama']!r}\n"
            f"    agirlik = {tasarim['agirlik']!r}\n"
            f"    gerekce = {tasarim['gerekce']!r}\n"
            f"    parametreler = {parametreler_satiri}\n\n"
            f"{tasarim['calistir_kodu']}\n"
        )

    def _atomik_yaz(self, yol: str, icerik: str) -> None:
        klasor = os.path.dirname(yol) or "."
        fd, gecici_yol = tempfile.mkstemp(dir=klasor, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(icerik)
                f.flush()
                os.fsync(f.fileno())
            os.replace(gecici_yol, yol)
        except Exception:
            if os.path.exists(gecici_yol):
                os.remove(gecici_yol)
            raise
