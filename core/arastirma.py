"""
Hazır Çözüm Araştırması
-------------------------
Kullanıcı "şunu yapan bir Node yaz" dediğinde ilk soru şu olmalı:
**bu iş için zaten bir çözüm var mı?** Var olan olgun bir aracı
sarmalamak, sıfırdan yazmaktan neredeyse her zaman iyidir.

Bu modül `genel_arastirma_sistemi_kural_seti_v2.md` ve
`iyi_arama_yapma_yontemi_kural_seti.md` dosyalarındaki kuralları
uygular:

    FAZ 1  istek analizi        — kaç kategori, tek çözüm yeter mi
    FAZ 2  arama stratejisi     — karmaşıklığa göre ölçeklenir
    FAZ 3  şeffaf log           — her arama kaydedilir, gizlenmez
    FAZ 4  eleme ve puanlama    — RAKAM VARSA rakam, yoksa nitelik
    FAZ 5  sunum                — karşıladıkları / karşılamadıkları
    FAZ 7  tavsiye

KURAL SETİNDE BULDUĞUM AÇIK
----------------------------
Kural seti "en fazla 5 aday göster" diyor ama **hiç aday
bulunamadığında** ne yapılacağını söylemiyor. Boş sonuç da bir
sonuçtur ve açıkça raporlanmalıdır: "aradım, yoktu" demek, sessizce
sıfır aday listelemekten farklıdır. `Arastirma.bos` bunu taşır.

İkinci açık: "sahte kesinlikten kaçın" deniyor ama yıldız sayısının
KENDİSİ de yanıltıcı olabilir (eski, terk edilmiş ama popüler depo).
Bu yüzden güncellik ayrı bir sinyal olarak taşınır.

ARAMA KAYNAĞI DEĞİŞTİRİLEBİLİR
-------------------------------
`AramaKaynagi` sözleşmesi: `ara(sorgu, adet) -> List[Aday]`.
Bugün GitHub var; yarın bir MCP arama sunucusu ya da başka bir motor
aynı sözleşmeyle eklenir. Gövdenin geri kalanı değişmez — bu, motor
değiştirilebilirliği ilkesinin (Bölüm 3) aynısıdır.
"""

from __future__ import annotations

import json
import logging
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, List, Optional

from .yardimci import kokler

logger = logging.getLogger("govde")

AZAMI_ADAY = 5
ZAMAN_ASIMI = 20

# Nitelik katmanları — rakam yoksa bunlar kullanılır (FAZ 4).
GUCLU = "güçlü aday"
KISMEN = "kısmen uyuyor"
ZAYIF = "zayıf aday"


@dataclass
class Aday:
    ad: str
    link: str = ""
    aciklama: str = ""
    yildiz: int = 0
    guncelleme: str = ""       # ISO tarih
    lisans: str = ""
    dil: str = ""
    kaynak: str = ""           # hangi arama kaynağından geldi

    # Modelin değerlendirmesi (FAZ 5 sunum biçimi)
    ozet: str = ""             # 1-2 cümle, jargonsuz
    karsilar: List[str] = field(default_factory=list)
    karsilamaz: List[str] = field(default_factory=list)
    ekstra: List[str] = field(default_factory=list)
    puan: int = 0              # 1-5, modelin verdiği

    @property
    def yasli_mi(self) -> bool:
        """
        Yıldız sayısı tek başına yanıltıcıdır: terk edilmiş ama popüler
        depolar vardır. Güncellik ayrı bir sinyal olarak taşınır.
        """
        if not self.guncelleme:
            return False
        try:
            tarih = datetime.fromisoformat(self.guncelleme.replace("Z", "+00:00"))
        except ValueError:
            return False
        return (datetime.now(timezone.utc) - tarih).days > 730

    @property
    def nitelik(self) -> str:
        if self.yildiz >= 1000 and not self.yasli_mi:
            return GUCLU
        if self.yildiz >= 100:
            return KISMEN if self.yasli_mi else GUCLU
        if self.yildiz >= 10:
            return KISMEN
        return ZAYIF

    def satir(self, sira: int) -> str:
        """FAZ 5 sunum biçimi — karşıladıkları / karşılamadıkları."""
        if self.puan:
            puan = "⭐" * self.puan + f" ({self.puan}/5)"
        elif self.yildiz:
            puan = f"⭐ {self.yildiz} yıldız"
        else:
            puan = f"🏷️ {self.nitelik}"
        parcalar = [f"{sira}) {self.ad} — {puan}"]
        if self.link:
            parcalar.append(f"   🔗 {self.link}")
        if self.aciklama:
            parcalar.append(f"   {self.aciklama[:160]}")
        notlar = []
        if self.dil:
            notlar.append(self.dil)
        if self.lisans:
            notlar.append(self.lisans)
        if self.guncelleme:
            notlar.append(f"son güncelleme {self.guncelleme[:10]}")
        if self.yasli_mi:
            notlar.append("⚠ 2 yıldır güncellenmemiş")
        if notlar:
            parcalar.append("   " + " · ".join(notlar))
        if self.ozet:
            parcalar.append(f"   {self.ozet}")
        for baslik, liste in (
            ("✅ Karşıladıkları", self.karsilar),
            ("❌ Karşılamadıkları", self.karsilamaz),
            ("➕ Ekstra", self.ekstra),
        ):
            if liste:
                parcalar.append(f"   {baslik}: " + "; ".join(liste))
        return "\n".join(parcalar)


@dataclass
class AramaAdimi:
    """FAZ 3 — her arama kaydedilir, gizlenmez."""

    no: int
    amac: str
    sorgu: str
    dil: str = "İngilizce"
    bulunan: int = 0
    sonuc: str = ""

    def metin(self) -> str:
        return (
            f"Adım {self.no} — {self.amac}\n"
            f"  Dil: {self.dil}\n"
            f"  Sorgu: `{self.sorgu}`\n"
            f"  Bulunan: {self.bulunan} sonuç — {self.sonuc}"
        )


@dataclass
class Arastirma:
    istek: str = ""
    adaylar: List[Aday] = field(default_factory=list)
    log: List[AramaAdimi] = field(default_factory=list)
    hata: str = ""
    tavsiye: str = ""          # "2 ve 3" gibi
    tavsiye_gerekce: str = ""

    @property
    def bos(self) -> bool:
        """
        Kural setindeki açık: hiç aday bulunmaması da bir SONUÇTUR.
        "Aradım, yoktu" demek, sessizce boş liste vermekten farklıdır.
        """
        return not self.adaylar

    def rapor(self) -> str:
        satirlar = []
        if self.adaylar:
            satirlar.append("BULUNAN HAZIR ÇÖZÜMLER")
            satirlar.append("")
            for i, a in enumerate(self.adaylar, 1):
                satirlar.append(a.satir(i))
                satirlar.append("")
        else:
            satirlar.append("HAZIR ÇÖZÜM BULUNAMADI")
            satirlar.append(
                "Arama yapıldı, uygun bir aday çıkmadı. Node sıfırdan yazılacak."
            )
            satirlar.append("")

        # FAZ 6 — kısa özet, logu tekrar anlatma
        diller = {}
        for adim in self.log:
            diller[adim.dil] = diller.get(adim.dil, 0) + 1
        if self.tavsiye:
            satirlar.append(f"TAVSİYE: {self.tavsiye}")
            if self.tavsiye_gerekce:
                satirlar.append(f"  {self.tavsiye_gerekce}")
            satirlar.append("")
        satirlar.append(
            "Arama özeti: %d arama (%s)"
            % (len(self.log), ", ".join(f"{s} {d}" for d, s in diller.items()) or "-")
        )
        if self.hata:
            satirlar.append(f"Not: {self.hata}")
        return "\n".join(satirlar)

    def log_metni(self) -> str:
        """FAZ 3 — tam log. Tek kaynak, başka yerde tekrarlanmaz."""
        return "\n\n".join(a.metin() for a in self.log)


# --------------------------------------------------------------------- #
# Arama kaynakları
# --------------------------------------------------------------------- #


class GitHubKaynagi:
    """
    GitHub depo araması. Anahtar gerektirmez (dakikada ~10 istek).

    Neden GitHub: "hazır çözüm var mı" sorusunun cevabı açık kaynak
    yazılımda çoğunlukla buradadır ve yıldız/güncellik/lisans gibi
    DOĞRULANABİLİR sinyaller verir — kural setinin istediği tam bu.
    """

    ad = "github"

    def __init__(self, jeton: Optional[str] = None):
        self.jeton = jeton

    def ara(self, sorgu: str, adet: int = 5) -> List[Aday]:
        url = (
            "https://api.github.com/search/repositories?q="
            + urllib.parse.quote(sorgu)
            + f"&sort=stars&order=desc&per_page={max(1, min(adet, 10))}"
        )
        basliklar = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "govde-arastirma",
        }
        if self.jeton:
            basliklar["Authorization"] = f"Bearer {self.jeton}"

        istek = urllib.request.Request(url, headers=basliklar)
        with urllib.request.urlopen(istek, timeout=ZAMAN_ASIMI) as cevap:
            veri = json.load(cevap)

        return [
            Aday(
                ad=x.get("full_name", ""),
                link=x.get("html_url", ""),
                aciklama=(x.get("description") or "").strip(),
                yildiz=int(x.get("stargazers_count") or 0),
                guncelleme=x.get("pushed_at") or "",
                lisans=((x.get("license") or {}).get("spdx_id") or ""),
                dil=x.get("language") or "",
                kaynak=self.ad,
            )
            for x in veri.get("items", [])
        ]


class WebKaynagi:
    """
    Genel web araması (DuckDuckGo HTML uç noktası, anahtarsız).

    GitHub yalnızca açık kaynak depoları görür. "Derin arama" ticari
    ürünleri, makaleleri ve karşılaştırma listelerini de kapsamalı —
    kural setindeki "bilinen bir ürünü çapa yaparak ara" tekniği ancak
    böyle işler.

    Yalnızca `derin` aramada kullanılır: normal aramada internete
    çıkmak gereksiz yavaşlatmadır.
    """

    ad = "web"
    UC = "https://html.duckduckgo.com/html/"

    def ara(self, sorgu: str, adet: int = 5) -> List[Aday]:
        import html as _html

        veri = urllib.parse.urlencode({"q": sorgu}).encode()
        istek = urllib.request.Request(
            self.UC,
            data=veri,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120 Safari/537.36"
                )
            },
        )
        with urllib.request.urlopen(istek, timeout=ZAMAN_ASIMI) as cevap:
            sayfa = cevap.read().decode("utf-8", errors="replace")

        adaylar = []
        desen = re.compile(
            r'result__a"[^>]*href="(?P<link>[^"]+)"[^>]*>(?P<ad>.*?)</a>'
            r'.*?result__snippet"[^>]*>(?P<ozet>.*?)</a>',
            re.S,
        )
        for eslesme in desen.finditer(sayfa):
            if len(adaylar) >= adet:
                break
            temiz = lambda m: _html.unescape(re.sub(r"<[^>]+>", "", m)).strip()
            link = _html.unescape(eslesme.group("link"))
            # DuckDuckGo yönlendirme sarmalar; gerçek adresi çıkar.
            if "uddg=" in link:
                link = urllib.parse.unquote(link.split("uddg=")[1].split("&")[0])
            adaylar.append(
                Aday(
                    ad=temiz(eslesme.group("ad"))[:120],
                    link=link,
                    aciklama=temiz(eslesme.group("ozet"))[:300],
                    kaynak=self.ad,
                )
            )
        return adaylar


class McpKaynagi:
    """
    MCP arama sunucusu üzerinden arama. Kullanıcı bir web arama MCP'si
    bağladıysa GitHub'ın göremediği şeyleri (ticari ürün, makale,
    yerel çözüm) de bulur.
    """

    ad = "mcp"

    def __init__(self, koprü, arac_adi: str):
        self.koprü = koprü
        self.arac_adi = arac_adi

    def ara(self, sorgu: str, adet: int = 5) -> List[Aday]:
        sonuc = self.koprü.calistir(self.arac_adi, {"query": sorgu, "count": adet})
        adaylar = []
        for x in (sonuc if isinstance(sonuc, list) else [])[:adet]:
            if not isinstance(x, dict):
                continue
            adaylar.append(
                Aday(
                    ad=str(x.get("title") or x.get("name") or "")[:120],
                    link=str(x.get("url") or x.get("link") or ""),
                    aciklama=str(x.get("snippet") or x.get("description") or "")[:300],
                    kaynak=self.ad,
                )
            )
        return adaylar


# --------------------------------------------------------------------- #
# Araştırmacı
# --------------------------------------------------------------------- #


class Arastirmaci:
    def __init__(
        self,
        kaynaklar: List,
        model_client=None,
        bildir: Optional[Callable[[str], None]] = None,
        derin_kaynaklar: Optional[List] = None,
    ):
        self.kaynaklar = [k for k in kaynaklar if k is not None]
        # Derin aramada devreye giren ek kaynaklar. Normal aramada
        # kullanılmaz: genel web araması yavaştır ve çoğu istek için
        # GitHub yeterlidir.
        self.derin_kaynaklar = [k for k in (derin_kaynaklar or []) if k is not None]
        self.model_client = model_client
        self._bildir = bildir or (lambda m: logger.info("[araştırma] %s", m))

    # ------------------------------------------------------------------ #

    def arastir(self, istek: str, derin: bool = False) -> Arastirma:
        """
        derin=False → keşif + tek doğrulama (2-3 arama)
        derin=True  → keşif + eş anlamlı sorgular + aday doğrulama

        Kural seti FAZ 2: arama sayısı karmaşıklığa göre ölçeklenir.
        Basit soruya tören yapılmaz, geniş araştırma 3 aramayla
        geçiştirilmez.
        """
        sonuc = Arastirma(istek=istek)
        if not self.kaynaklar:
            sonuc.hata = "arama kaynağı yok (internet erişimi kapalı olabilir)"
            return sonuc

        sorgular = self._sorgu_uret(istek, derin)
        havuz: List[Aday] = []
        kullanilacak = self.kaynaklar + (self.derin_kaynaklar if derin else [])

        for no, (amac, sorgu) in enumerate(sorgular, 1):
            self._bildir(f"arama {no}/{len(sorgular)}: {sorgu[:60]}")
            adim = AramaAdimi(no=no, amac=amac, sorgu=sorgu)
            bulunan = self._ara(sorgu, adim, kullanilacak)
            havuz.extend(bulunan)
            sonuc.log.append(adim)

            # Keşif hiçbir şey bulmadıysa daha dar sorgularla devam etmek
            # anlamsız (kural seti: "zayıf sonuçta terim değiştir").
            if no == 1 and not bulunan and not derin:
                adim.sonuc += " — keşif boş, aramaya devam edilmedi"
                break

        sonuc.adaylar = self._ele(havuz, istek)
        if sonuc.adaylar:
            self._degerlendir(istek, sonuc)
        return sonuc

    def _degerlendir(self, istek: str, sonuc: "Arastirma") -> None:
        """
        Adayları isteğe göre değerlendirir ve TAVSİYE verir.

        Kullanıcıyı beş adayla baş başa bırakmak yardım değildir:
        "hangisi benim işime yarar" sorusunun cevabı listede yok.
        Model karşılaştırır, sistem tavsiye eder — seçim yine
        kullanıcınındır.
        """
        if not self.model_client:
            return
        liste = "\n".join(
            f"{i}) {a.ad} — {a.yildiz} yıldız — {a.aciklama[:160]}"
            for i, a in enumerate(sonuc.adaylar, 1)
        )
        try:
            from .yardimci import json_ayikla

            veri = json_ayikla(
                self.model_client.decide(
                    _DEGERLENDIRME_PROMPT.format(istek=istek, adaylar=liste),
                    agirlik="hafif",
                )
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Adaylar değerlendirilemedi: %s", exc)
            return
        if not isinstance(veri, dict):
            return

        for madde in veri.get("degerlendirmeler") or []:
            if not isinstance(madde, dict):
                continue
            try:
                sira = int(madde.get("sira", 0))
            except (TypeError, ValueError):
                continue
            if not (1 <= sira <= len(sonuc.adaylar)):
                continue
            a = sonuc.adaylar[sira - 1]
            a.ozet = str(madde.get("ozet", ""))[:300]
            a.karsilar = [str(x) for x in (madde.get("karsilar") or [])][:5]
            a.karsilamaz = [str(x) for x in (madde.get("karsilamaz") or [])][:5]
            a.ekstra = [str(x) for x in (madde.get("ekstra") or [])][:5]
            try:
                a.puan = max(0, min(5, int(madde.get("puan", 0))))
            except (TypeError, ValueError):
                a.puan = 0

        sonuc.tavsiye = str(veri.get("tavsiye", ""))[:120]
        sonuc.tavsiye_gerekce = str(veri.get("tavsiye_gerekce", ""))[:300]

    def _ara(self, sorgu: str, adim: AramaAdimi, kaynaklar=None) -> List[Aday]:
        bulunan: List[Aday] = []
        for kaynak in kaynaklar if kaynaklar is not None else self.kaynaklar:
            try:
                bulunan.extend(kaynak.ara(sorgu, AZAMI_ADAY))
            except Exception as exc:  # noqa: BLE001
                logger.warning("Arama başarısız (%s): %s", kaynak.ad, exc)
                adim.sonuc = f"{kaynak.ad} kaynağı hata verdi: {str(exc)[:60]}"
        adim.bulunan = len(bulunan)
        if not adim.sonuc:
            adim.sonuc = (
                f"{len(bulunan)} aday bulundu"
                if bulunan
                else "sonuç yok — bu sorgu bir şey getirmedi"
            )
        return bulunan

    # ------------------------------------------------------------------ #

    def _sorgu_uret(self, istek: str, derin: bool) -> List[tuple]:
        """
        Sorgular modelden istenir; model yoksa kelime yığınına düşülür.

        Kural seti: "Sorgu bir soru değil, sonuç sayfasının başlığı gibi
        olmalı." Arama motorları soruya değil anahtar kelime örtüşmesine
        göre çalışır.
        """
        varsayilan = [("keşif — hangi adaylar var", _anahtar_yigini(istek))]
        if not self.model_client:
            return varsayilan

        adet = 4 if derin else 2
        prompt = (
            "Aşağıdaki ihtiyaç için GitHub'da hazır açık kaynak çözüm "
            f"aramak üzere {adet} farklı arama sorgusu üret.\n\n"
            "KURALLAR:\n"
            "- Sorgu bir SORU değil, anahtar kelime yığını olsun.\n"
            "- İngilizce yaz (açık kaynak ekosistemi İngilizce zengin).\n"
            "- Her sorgu farklı bir açıdan yaklaşsın (eş anlamlı terimler, "
            "farklı teknoloji adları).\n"
            "- 3-6 kelime; GitHub araması tüm kelimeleri birden arar, "
            "uzun sorgu sonuç bulamaz.\n"
            "- İstek uzun ve çok maddeliyse ÖZÜNÜ al: 'dosya açsın, "
            "program yüklesin, oyun kontrol etsin' → 'desktop automation "
            "control'. Maddeleri tek tek sorguya çevirme.\n\n"
            f"İhtiyaç: {istek}\n\n"
            'Yalnızca şu biçimde JSON döndür: {"sorgular": ["...", "..."]}'
        )
        try:
            from .yardimci import json_ayikla

            veri = json_ayikla(self.model_client.decide(prompt, agirlik="hafif"))
            sorgular = [
                str(s).strip()
                for s in (veri or {}).get("sorgular", [])
                if str(s).strip()
            ][:adet]
        except Exception as exc:  # noqa: BLE001
            logger.warning("Sorgu üretilemedi: %s", exc)
            return varsayilan

        if not sorgular:
            return varsayilan
        amaclar = ["keşif — hangi adaylar var"] + [
            "eş anlamlı terimlerle genişletme" for _ in sorgular[1:]
        ]
        return list(zip(amaclar, sorgular))

    @staticmethod
    def _alakali_mi(aday: Aday, kokler_) -> bool:
        """
        Arama motoru her zaman bir şey döndürür — alakasız olsa bile.
        Canlı kullanımda "bilgisayarı kontrol eden sistem" isteğine
        WinSCP, bir Nginx DDoS betiği ve bir yatak ısıtıcısı uygulaması
        döndü. Aday, istekle en az bir kök paylaşmalı.
        """
        if len(kokler_) < 2:
            return True   # istek çok kısa: eleme yapacak kadar bilgi yok
        havuz = kokler(f"{aday.ad} {aday.aciklama}")
        ortak = kokler_ & havuz

        # TEK kelime eşleşmesi yetmez: "control Eight Sleep mattresses"
        # yalnızca "control" yüzünden geçiyordu. İki kök şart.
        return len(ortak) >= 2

    @staticmethod
    def _ele(havuz: List[Aday], istek: str = "") -> List[Aday]:
        """FAZ 4 — yinelenenleri at, en fazla 5 aday bırak."""
        istek_kokleri = kokler(istek)
        gorulen = set()
        benzersiz = []
        for a in havuz:
            anahtar = (a.link or a.ad).lower()
            if anahtar in gorulen:
                continue
            if not Arastirmaci._alakali_mi(a, istek_kokleri):
                continue
            gorulen.add(anahtar)
            benzersiz.append(a)

        # Sıralama: yıldız birincil, ama yaşlı depolar geriye düşer.
        benzersiz.sort(key=lambda a: (a.yasli_mi, -a.yildiz))
        return benzersiz[:AZAMI_ADAY]


def _anahtar_yigini(istek: str) -> str:
    """Model yoksa: cümleyi kaba bir anahtar kelime yığınına indir."""
    kelimeler = [
        k
        for k in re.split(r"\W+", (istek or "").lower(), flags=re.UNICODE)
        if len(k) > 3
    ][:5]
    return " ".join(kelimeler) or (istek or "")[:60]


_DEGERLENDIRME_PROMPT = """Bir kullanıcı şunu istedi:
{istek}

Arama şu adayları buldu:
{adaylar}

Her adayı kullanıcının isteğine göre değerlendir ve hangilerini
kullanmasını tavsiye ettiğini söyle.

KURALLAR:
- "karsilamaz" alanını mutlaka doldur. Hiçbir araç her şeyi yapmaz;
  eksiğini söylemeyen bir değerlendirme işe yaramaz.
- Puan 1-5: isteği ne kadar karşıladığı + ne kadar güvenilir olduğu.
- Tavsiye birden fazla olabilir ("2 ve 3") ya da hiçbiri
  ("hiçbiri — sıfırdan yazmak daha iyi").
- Jargona boğma; kullanıcı ne işe yaradığını anlasın.

Yalnızca şu biçimde JSON döndür:
{{"degerlendirmeler": [
   {{"sira": 1, "puan": 4, "ozet": "ne işe yarar, 1-2 cümle",
     "karsilar": ["..."], "karsilamaz": ["..."], "ekstra": ["..."]}}
 ],
 "tavsiye": "2 ve 3",
 "tavsiye_gerekce": "neden bunlar"}}"""
