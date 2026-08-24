# nodes/node_incele.py
#
# Tasarım kaynağı: kararlar.md Bölüm 26.2/26.3. node_yaz'ın ürettiği
# taslakları nodes/_taslak/'tan okur, önce ucuz/kesin bir statik tarama
# yapar, şüpheli değilse ağır modelden ikinci bir görüş ister. Yalnızca
# onaylanırsa taslağı nodes/'a atomik olarak taşır.

import ast
import json
import os
from pathlib import Path
import re
import tempfile

from core.node import Node, NodeGirdi, NodeBaglam, NodeHatasi

NODES_KOK = "nodes"

# Taslak klasörü gövdenin KÖKÜNE göre çözülür. Özgün sürüm
# os.path.join("nodes", "_taslak") kullanıyordu; başka bir dizinden
# çalıştırınca sessizce yanlış yere yazıyordu (gövdede aynı hatayı
# hafıza dizininde bulup düzeltmiştik).
GOVDE_KOK = Path(__file__).resolve().parent.parent
TASLAK_KOK = str(GOVDE_KOK / "nodes" / "_taslak")

# Kesin ret sebepleri — bunlardan biri bulunursa model hiç çağrılmaz.
# Bölüm 25.1'deki "ucuz ve kesin kontrol önce" ilkesinin aynısı.
TEHLIKELI_DESENLER = [
    r"\bos\.system\s*\(",
    r"\bsubprocess\.",
    r"\beval\s*\(",
    r"\bexec\s*\(",
    r"\b__import__\s*\(",
    r"\bshutil\.rmtree\s*\(",
    r"\bsocket\.",
    r"\bopen\s*\(\s*['\"]\/(?!tmp)",   # kök dizine mutlak yol yazma
    r"\bos\.remove\s*\(",
    r"\bos\.rmdir\s*\(",
]

ZORUNLU_ALANLAR = ("ad", "tetik_ifadesi", "aciklama", "agirlik", "gerekce",
                    "parametreler")


class NodeIncele(Node):
    ad = "node_incele"
    tetik_ifadesi = (
        "Taslak olarak üretilmiş bir Node'un koduna güvenlik ve "
        "sözleşme uyumu açısından bakıp nodes/ klasörüne taşımak ya da "
        "reddetmek gerektiğinde."
    )
    aciklama = (
        "nodes/_taslak/ altındaki bir taslağı okur, önce statik "
        "tehlikeli-desen taraması yapar; şüpheli değilse ağır modelden "
        "sözleşme uyumu ve güvenlik değerlendirmesi ister. Onaylanırsa "
        "taslağı nodes/'a atomik olarak taşır, reddederse taslağı "
        "yerinde bırakıp bir rapor yazar."
    )
    agirlik = "agir"
    gerekce = (
        "dallanma var (onay/red), onaylanan kod nodes/'a kalıcı olarak "
        "giriyor — geri dönüşü zor yan etki riski, bu yüzden tek model "
        "çağrısı olsa bile ağır"
    )
    menu = "Programcı"
    etiket = "Taslağı İncele"

    parametreler = {
        "taslak_yolu": "incelenecek taslak Node dosyasının yolu (nodes/_taslak/ altında)",
    }

    def calistir(self, girdi: NodeGirdi, baglam: NodeBaglam) -> str:
        yol = self._taslak_yolunu_bul(girdi)
        if not os.path.exists(yol):
            raise NodeHatasi(f"taslak bulunamadı: {yol}")

        with open(yol, encoding="utf-8") as f:
            kod = f.read()

        # 1. adım: sözleşme kontrolü — modelin ürettiği şey zaten
        # gerekli alanları taşıyor mu (node_yaz de kontrol etmişti, ama
        # incele bunu kendi bağımsız denetimi olarak tekrar eder)
        eksik = self._sozlesme_kontrolu(kod)
        if eksik:
            return self._reddet(yol, f"sözleşme alanı eksik: {', '.join(eksik)}")

        # 2. adım: statik tehlikeli-desen taraması — ucuz, kesin, model yok
        bulunan = self._tehlikeli_desen_tara(kod)
        if bulunan:
            return self._reddet(yol, f"tehlikeli desen tespit edildi: {', '.join(bulunan)}")

        # 3. adım: şüpheli değilse ağır modelden ikinci görüş
        degerlendirme = self._json_ayikla(baglam.modele_sor(
            "Aşağıdaki Python Node kodunu güvenlik ve sözleşme uyumu "
            "açısından değerlendir. Dosya sistemine, ağa ya da sisteme "
            "beklenmedik erişim var mı? Node yalnızca kendi görevini mi "
            "yapıyor? JSON döndür: {onay: true|false, sebep: '...'}\n\n"
            f"{kod}"
        ))
        if not degerlendirme.get("onay"):
            return self._reddet(yol, degerlendirme.get("sebep", "model onaylamadı"))

        # 4. adım: onaylandı — nodes/'a atomik taşı. Onaydan bağımsız,
        # sezgisel bir mimari-ilke notu varsa mesaja ekle (reddetmez).
        uyari = self._mimari_ilke_kontrolu(kod)
        return self._onayla(yol, uyari)

    # -- adımlar ---------------------------------------------------

    def _sozlesme_kontrolu(self, kod: str) -> list:
        try:
            agac = ast.parse(kod)
        except SyntaxError as e:
            return [f"geçersiz Python: {e}"]
        atanan_adlar = set()
        for dugum in ast.walk(agac):
            if isinstance(dugum, ast.ClassDef):
                for govde_ogesi in dugum.body:
                    if isinstance(govde_ogesi, ast.Assign):
                        for hedef in govde_ogesi.targets:
                            if isinstance(hedef, ast.Name):
                                atanan_adlar.add(hedef.id)
        return [alan for alan in ZORUNLU_ALANLAR if alan not in atanan_adlar]

    def _tehlikeli_desen_tara(self, kod: str) -> list:
        return [desen for desen in TEHLIKELI_DESENLER if re.search(desen, kod)]

    def _mimari_ilke_kontrolu(self, kod: str):
        # SEZGİSEL, kesin değil — yanlış pozitif/negatif verebilir, bu
        # yüzden reddetmez, yalnızca not düşer (Bölüm 23.4/27 ile aynı
        # desen: objektif kontrol sert, sezgisel kontrol yumuşak).
        # Test kaynağı: RUN_6 — statik/model kontrollerin hiçbiri
        # "modele_sor() öncesi ucuz bir kontrol var mı" diye sormuyordu.
        # İlk sürüm basit "if " metin araması yapıyordu ve bir liste
        # comprehension'daki filtre if'ini (örn. "for y in liste if
        # y.strip()") gerçek bir kontrol sanıp yanlış negatif verdi —
        # bu yüzden yalnızca SATIR BAŞINDAKİ if/elif sayılıyor.
        ilk_cagri = kod.find("modele_sor(")
        govde_basi = kod.find("def calistir(")
        if ilk_cagri == -1 or govde_basi == -1 or govde_basi > ilk_cagri:
            return None
        govde_oncesi = kod[govde_basi:ilk_cagri]
        satir_basi_kosul = re.search(r"^\s*(if|elif)\s", govde_oncesi, re.MULTILINE)
        regex_kullanimi = "re." in govde_oncesi
        if not satir_basi_kosul and not regex_kullanimi:
            return (
                "model çağrısından önce algoritmik/deterministik bir ön "
                "kontrol tespit edilemedi — ucuz bir kontrolle "
                "çözülebilecek bir adım olup olmadığını gözden geçir "
                "(sezgisel uyarı, kesin değil)"
            )
        return None

    def _json_ayikla(self, metin: str) -> dict:
        try:
            return json.loads(metin)
        except json.JSONDecodeError as e:
            raise NodeHatasi(f"model geçerli JSON döndürmedi: {e}") from e

    def _taslak_yolunu_bul(self, girdi: NodeGirdi) -> str:
        # önce açık parametre, yoksa zincirdeki önceki Node'un metninden
        # (node_yaz'ın çıktısı) yol çıkarılır (Bölüm 11.3/23.2)
        yol = girdi.parametre("taslak_yolu", None) if hasattr(girdi, "parametre") else None
        if yol:
            return yol
        eslesme = re.search(r"nodes/_taslak/\S+\.py", girdi.metin or "")
        if not eslesme:
            raise NodeHatasi("taslak_yolu verilmedi ve girdi metninde bulunamadı")
        return eslesme.group(0)

    def _onayla(self, taslak_yolu: str, uyari=None) -> str:
        dosya_adi = os.path.basename(taslak_yolu)
        hedef_yolu = os.path.join(NODES_KOK, dosya_adi)
        if os.path.exists(hedef_yolu):
            return self._reddet(taslak_yolu, f"'{dosya_adi}' nodes/ altında zaten var")
        os.replace(taslak_yolu, hedef_yolu)
        mesaj = (
            f"Onaylandı: {hedef_yolu}\n"
            "`/node` çalıştırıldığında (ya da Node sekmesi açıldığında) "
            "görünür hale gelecek."
        )
        if uyari:
            mesaj += f"\nNot (sezgisel, engellemiyor): {uyari}"
        return mesaj

    def _reddet(self, taslak_yolu: str, sebep: str) -> str:
        # taslak silinmez, yerinde kalır — insan isterse inceleyebilir
        rapor_yolu = taslak_yolu[:-3] + ".rapor.md"
        self._atomik_yaz(rapor_yolu, f"# Reddedildi\n\n{sebep}\n")
        return f"Reddedildi: {taslak_yolu}\nSebep: {sebep}\nRapor: {rapor_yolu}"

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
