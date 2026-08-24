"""
Dispatcher — hangi Node'lar, hangi sırayla, hangi parametrelerle
------------------------------------------------------------------
Dispatcher bir yapay zekâ DEĞİLDİR (Bölüm 4). Kendi kimliği, kişiliği,
sohbet rolü yoktur. Kararlarını üretmek için hafif modeli yalnızca bir
araç olarak çağırır.

Gövdeye slot üzerinden takılır (Bölüm 17.1) — gövdenin akışı değişmez.

ÜÇ YOL
------
    mesaj
      │
      ├─ 1. Kullanıcı tetikleyicisi eşleşti mi?  (tetikleyiciler.yaml)
      │        evet → o Node doğrudan çalışır. MODEL HİÇ ÇAĞRILMAZ.
      │
      ├─ 2. Cümlede bir eylem fiili var mı?  ("oluştur", "hazırla", ...)
      │        evet → Karar Modu ile seçim (iki aşamalı)
      │
      └─ 3. Hiçbiri → None döner, mesaj normal sohbet olarak akar.

Bölüm 58'den beri "seçim" yalnızca Node değil, çalıştırılabilir
Plugin'leri de kapsar — ikisi `_adaylar()`'da TEK havuzda, aynı
puanlamayla yarışır. Dispatcher'a göre ikisi arasında fark yoktur;
yalnızca çalıştırma anında (`_parca_calistir`) dallanır: Node ayrı
süreçte çalışır (B-01), Plugin bu süreçte doğrudan çalışır ama
çağırdığı Node'lar yine ayrı süreçtedir.

Üçüncü yolun varlığı önemlidir: "nasılsın" gibi her mesaj için karar
modeli çağrılsaydı sohbet iki model çağrısına çıkar ve gövde belirgin
şekilde yavaşlardı.

ZİNCİR KURALLARI (Bölüm 14)
---------------------------
- En fazla `azami_adim` adım (varsayılan 5, konfigüre edilebilir).
- Node'lar birbirini tanımaz; A'nın çıktısını B'nin girdisine
  Dispatcher bağlar.
- Hata olursa zincir durur, o ana kadar tamamlananlar ŞEFFAF gösterilir,
  hangi adımda hata olduğu söylenir, "iş tamamlandı" denmez.
- Yeniden planlama (13.3) bir istisnadır ve adım bütçesinden düşülür
  (14.4), böylece sınır dolanılamaz.
"""

from __future__ import annotations

import json
import logging
import time
import re
from dataclasses import dataclass
from typing import Callable, List, Optional

from .config import AGIR, HAFIF
from .node import MOD, Node, NodeBaglam, NodeGirdi, NodeHatasi, YenidenPlanla
from .node_defteri import NodeDefteri
from .parca_defteri import ParcaDefteri
from .plugin import Plugin, PluginBaglam
from .slot import SlotContext, SlotHandler
from .tetikleyiciler import TetikDefteri

from .yardimci import json_ayikla as _json_ayikla
from .yardimci import kirp, ortusme_puani

logger = logging.getLogger("govde")

# Eylem fiili sezgiseli: "yapay zeka" -> "yap" saymasın diye, kökten
# sonra yalnızca bilinen çekim ekleri kabul edilir.
# Bir Node'un çıktısı zincirde sonraki adıma girdi olur; sınırsız
# büyümesi hem belleği hem model bağlamını taşırır (B-08).
AZAMI_ADIM_CIKTI = 40_000

# Ön eleme puanı bu eşiği geçerse, cümlede eylem fiili olmasa bile
# istek bir iş isteği sayılır ve Karar Modu'na gider.
GUCLU_ESIK = 2

EK_KUMESI = {
    "", "ar", "er", "ır", "ir", "ur", "ür", "sın", "sin", "sun", "sün",
    "ın", "in", "un", "ün", "alım", "elim", "sana", "sanıza", "senize",
    "abilir", "ebilir", "acak", "ecek", "dı", "di", "du", "dü",
    "ıyor", "iyor", "uyor", "üyor", "malı", "meli", "ayım", "eyim",
}


@dataclass
class Adim:
    node_adi: str
    parametreler: dict


class Dispatcher(SlotHandler):
    name = "dispatcher"

    def __init__(
        self,
        model_client,
        node_defteri: NodeDefteri,
        tetik_defteri: Optional[TetikDefteri] = None,
        azami_adim: int = 5,
        aday_sayisi: int = 5,
        eylem_fiilleri: Optional[List[str]] = None,
        bildir: Optional[Callable[[str], None]] = None,
        kod_hizmeti=None,
        yurutucu=None,
        gunluk=None,
        parca_defteri: Optional[ParcaDefteri] = None,
    ):
        self.model_client = model_client
        self.defter = node_defteri
        # Plugin havuzu isteğe bağlıdır — verilmezse Dispatcher yalnızca
        # Node'larla çalışır, bugünkü davranış birebir korunur (Bölüm 58).
        self.parca_defteri = parca_defteri
        self.tetikler = tetik_defteri or TetikDefteri()
        self.azami_adim = max(1, azami_adim)
        self.aday_sayisi = max(1, aday_sayisi)
        self.eylem_fiilleri = [f.lower() for f in (eylem_fiilleri or [])]
        self.kod_hizmeti = kod_hizmeti
        self._bildir = bildir or (lambda mesaj: logger.info("[dispatcher] %s", mesaj))
        self._arac_baglami_verildi = False
        # Ayrı süreç yürütücüsü. None ise Node bu süreçte çağrılır —
        # hızlı ama zaman aşımı yok (B-01).
        self.yurutucu = yurutucu
        self.gunluk = gunluk

    # ------------------------------------------------------------------ #
    # Slot girişi
    # ------------------------------------------------------------------ #

    def before_model(self, ctx: SlotContext) -> Optional[str]:
        metin = ctx.user_input

        # 1. Kullanıcı tetikleyicisi — model hiç çağrılmaz.
        eslesme = self.tetikler.eslestir(metin)
        if eslesme:
            tetiklenen = self.defter.bul(eslesme.node_adi)
            if tetiklenen is not None and getattr(tetiklenen, "tur", "") == MOD:
                return (
                    f"'{eslesme.node_adi}' bir mod: tek başına çalışamaz, "
                    "girdisi bir önceki adımdan gelmeli. Tetikleyici doğrudan "
                    "bir modu gösteremez."
                )
            if self.defter.bul(eslesme.node_adi) is None:
                return (
                    f"'{eslesme.tetikleyici.de}' tetikleyicisi "
                    f"'{eslesme.node_adi}' Node'unu arıyor ama böyle bir Node "
                    "kayıtlı değil. /node ile bakabilirsiniz."
                )
            logger.info("Tetikleyici eşleşti: %s", eslesme.tetikleyici.de)
            self._gunluge(
                "tetikleyici '%s' eşleşti → %s (model kararı yok)"
                % (eslesme.tetikleyici.de, eslesme.node_adi)
            )
            return self._zinciri_yurut(
                [Adim(eslesme.node_adi, eslesme.parametreler)], metin
            )

        if not self.defter.nodelar and not self._calisabilir_pluginler():
            return None

        # 2. Bu bir iş isteği mi? İki sinyal aranır:
        #    - eylem fiili ("oku", "özetle", "oluştur")
        #    - ön elemenin güçlü bir eşleşme bulması (Node ya da Plugin)
        #
        #    Yalnızca fiile bakmak yetmiyordu: "deneme.txt dosyasında ne
        #    yazıyor" cümlesinde fiil listede yok, Dispatcher hiç devreye
        #    girmiyor ve model "dosyalara erişemem" diyordu — elinde
        #    dosya_oku Node'u varken. İkinci sinyal bunu kapatıyor.
        fiil_var = self._eylem_var(metin)
        adaylar = self._adaylar(metin)
        guclu = self._guclu_eslesme(metin, adaylar)

        if not fiil_var and not guclu:
            return None

        # 3. Karar Modu ile plan.
        plan = self._plan_iste(metin, adaylar)
        if plan is None:
            # Sohbete düşülüyor — ama model, elinde araç OLDUĞUNU bilsin.
            # Aksi halde "dosyalara erişemem" gibi yanlış bir cevap üretir
            # ve kullanıcı sistemin yeteneğini olmadığını sanır.
            logger.info("Geçerli plan üretilemedi, sohbete düşülüyor.")
            self._arac_baglami_ekle(ctx, adaylar)
            return None

        return self._zinciri_yurut(plan, metin)

    def _gunluge(self, metin: str, sure: float = 0.0) -> None:
        if self.gunluk:
            self.gunluk.adim(metin, sure)

    def _calisabilir_pluginler(self) -> List[Plugin]:
        if self.parca_defteri is None:
            return []
        return self.parca_defteri.calisabilir_pluginler()

    def _parca_bul(self, ad: str) -> Optional[object]:
        """Önce Node defterine, bulunamazsa çalıştırılabilir plugin'lere bakar."""
        node = self.defter.bul(ad)
        if node is not None:
            return node
        if self.parca_defteri is None:
            return None
        kayit = self.parca_defteri.plugin_bul(ad)
        if kayit is not None and kayit.calisabilir:
            return kayit.plugin
        return None

    def _adaylar(self, metin: str) -> List[object]:
        """
        Ön eleme — Bölüm 58: Node ve çalıştırılabilir Plugin'ler TEK
        havuzda, aynı ucuz kelime-örtüşmesiyle elenir. Dispatcher'a göre
        ikisi arasında yapısal fark yok; ikisinin de `ad`,
        `tetik_ifadesi`, `parametreler` alanı var.

        `NodeDefteri.adaylar()`'ı burada tekrar kullanmıyoruz çünkü onun
        "hiçbiri tutmadıysa ilk K'yı ver" düşüşü yalnızca Node havuzuna
        bakar; iki ayrı defterde bağımsız düşüş, ikisi de aynı anda boş
        dönmezse aday sayısını `aday_sayisi`'nin üstüne taşırdı.
        """
        havuz: List[object] = list(self.defter.nodelar) + self._calisabilir_pluginler()
        if not havuz:
            return []

        puanli = [
            (
                ortusme_puani(
                    metin, parca.ad,
                    f"{parca.tetik_ifadesi} {' '.join(parca.parametreler)}",
                ),
                parca,
            )
            for parca in havuz
        ]
        puanli.sort(key=lambda ikili: ikili[0], reverse=True)
        secili = [parca for puan, parca in puanli if puan > 0][: self.aday_sayisi]
        return secili or havuz[: self.aday_sayisi]

    def _guclu_eslesme(self, metin: str, adaylar: List[object]) -> bool:
        """
        Ön eleme bir Node'u ya da Plugin'i belirgin şekilde işaret
        ediyor mu? Ucuz kelime örtüşmesi; model çağrılmaz.
        """
        return any(
            ortusme_puani(metin, parca.ad, parca.tetik_ifadesi) >= GUCLU_ESIK
            for parca in adaylar
        )

    def _arac_baglami_ekle(self, ctx: SlotContext, adaylar: List[object]) -> None:
        """
        Modele "senin şu araçların var" der. Oturumda BİR KEZ eklenir:
        `add_system` biriktirdiği için her mesajda eklemek sistem
        mesajını şişirirdi.
        """
        if self._arac_baglami_verildi or not adaylar:
            return
        tum_araclar = list(self.defter.nodelar) + self._calisabilir_pluginler()
        satirlar = [f"- {n.ad}: {n.tetik_ifadesi}" for n in tum_araclar[:12]]
        ctx.extra_context.append(
            "[Araçların]\n"
            "Bu gövdeye bağlı, gerçekten çalışan araçlar var. Kullanıcı bu "
            "işlerden birini isterse 'yapamam' ya da 'erişimim yok' DEME; "
            "isteği net bir komut biçiminde tekrar etmesini öner "
            "(örn. 'şu dosyayı oku ve özetle').\n"
            + "\n".join(satirlar)
        )
        self._arac_baglami_verildi = True

    # ------------------------------------------------------------------ #
    # 2. yol: eylem fiili sezgiseli
    # ------------------------------------------------------------------ #

    def _eylem_var(self, metin: str) -> bool:
        for kelime in re.split(r"\W+", (metin or "").lower(), flags=re.UNICODE):
            if not kelime:
                continue
            for kok in self.eylem_fiilleri:
                if kelime == kok:
                    return True
                if kelime.startswith(kok) and kelime[len(kok) :] in EK_KUMESI:
                    return True
        return False

    # ------------------------------------------------------------------ #
    # 3. yol: Karar Modu
    # ------------------------------------------------------------------ #

    def _plan_iste(
        self, metin: str, adaylar: Optional[List[object]] = None
    ) -> Optional[List[Adim]]:
        """
        İki aşamalı seçim (Bölüm 12.3): önce ucuz ön eleme, sonra Karar
        Modu. Model bozuk JSON dönerse BİR KEZ daha sorulur; yine
        bozuksa sohbete düşülür.
        """
        if adaylar is None:
            adaylar = self._adaylar(metin)
        if not adaylar:
            return None

        prompt = self._karar_prompt(metin, adaylar)
        for deneme in (1, 2):
            try:
                ham = self.model_client.decide(prompt)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Karar Modu çağrısı başarısız (%d): %s", deneme, exc)
                continue

            plan = self._plani_dogrula(ham)
            if plan is not None:
                return plan
            logger.warning("Karar Modu geçersiz plan döndürdü (deneme %d).", deneme)
        return None

    def _karar_prompt(self, metin: str, adaylar: List[object]) -> str:
        satirlar = []
        for parca in adaylar:
            params = ", ".join(
                f'"{ad}" ({aciklama})' for ad, aciklama in parca.parametreler.items()
            )
            satirlar.append(
                f"- {parca.ad}: {parca.tetik_ifadesi}"
                + (f" Parametreler: {params}" if params else " Parametre almaz.")
            )

        return (
            "Bir kullanıcı isteği için hangi araçların çalıştırılacağına karar ver.\n\n"
            f"Kullanıcı isteği:\n{metin}\n\n"
            "Kullanılabilir araçlar:\n" + "\n".join(satirlar) + "\n\n"
            "Kurallar:\n"
            "- Yalnızca yukarıdaki araçları kullan, yeni isim uydurma.\n"
            f"- En fazla {self.azami_adim} adım planla.\n"
            "- Araçlar sırayla çalışır; bir aracın çıktısı sonrakinin girdisi olur.\n"
            "- Hiçbiri uygun değilse boş bir adim listesi döndür.\n\n"
            "Yalnızca şu biçimde JSON döndür, başka hiçbir şey yazma:\n"
            '{"adimlar": [{"node": "ad", "parametreler": {"alan": "deger"}}], '
            '"gerekce": "kısa açıklama"}'
        )

    def _plani_dogrula(self, ham: str) -> Optional[List[Adim]]:
        """Modelin çıktısına güvenilmez: her madde deftere karşı doğrulanır."""
        veri = _json_ayikla(ham)
        if not isinstance(veri, dict):
            return None

        adimlar = veri.get("adimlar")
        if not isinstance(adimlar, list) or not adimlar:
            return None
        if len(adimlar) > self.azami_adim:
            logger.warning(
                "Plan %d adım istedi, sınır %d — reddedildi.",
                len(adimlar),
                self.azami_adim,
            )
            return None

        sonuc: List[Adim] = []
        for sira, madde in enumerate(adimlar):
            if not isinstance(madde, dict):
                return None
            ad = str(madde.get("node", "")).strip()
            parca = self._parca_bul(ad)
            if parca is None:
                logger.warning("Plan var olmayan araç istedi: %r", ad)
                return None
            # Bir 'mod' tek başına anlamsızdır: girdisi önceki adımdan
            # gelmek zorundadır, dolayısıyla zinciri başlatamaz.
            # (Plugin'de 'tur' kavramı yok — getattr her zaman "" döner,
            # bu kontrol yalnızca Node'u etkiler.)
            if sira == 0 and getattr(parca, "tur", "") == MOD:
                logger.warning("Plan bir modu ilk adım olarak istedi: %r", ad)
                return None
            params = madde.get("parametreler") or {}
            if not isinstance(params, dict):
                return None
            sonuc.append(Adim(ad, {str(k): str(v) for k, v in params.items()}))

        if veri.get("gerekce"):
            logger.info("Plan gerekçesi: %s", str(veri["gerekce"])[:200])
        self._gunluge(
            "plan: %s%s"
            % (
                " → ".join(a.node_adi for a in sonuc),
                (" — %s" % str(veri.get("gerekce"))[:120]) if veri.get("gerekce") else "",
            )
        )
        return sonuc

    # ------------------------------------------------------------------ #
    # Zincir yürütme
    # ------------------------------------------------------------------ #

    def _zinciri_yurut(self, plan: List[Adim], istek: str) -> str:
        kuyruk = list(plan)
        tamamlanan: List[tuple] = []
        akan_metin = istek
        butce = self.azami_adim
        yeniden_planlandi = False

        while kuyruk:
            if butce <= 0:
                return self._rapor(
                    tamamlanan,
                    hata=(
                        f"Zincir {self.azami_adim} adım sınırına ulaştı. "
                        "İsteği daha küçük parçalara bölmeyi deneyin."
                    ),
                )

            adim = kuyruk.pop(0)
            butce -= 1
            parca = self._parca_bul(adim.node_adi)
            if parca is None:  # pragma: no cover
                return self._rapor(tamamlanan, hata=f"Araç kayboldu: {adim.node_adi}")

            self._gecis_bildir(parca)

            basla = time.time()
            try:
                cikti = self._parca_calistir(parca, akan_metin, adim.parametreler)
                self._gunluge(
                    "%s çalıştı [%s]"
                    % (parca.ad, getattr(parca, "agirlik", "plugin")),
                    time.time() - basla,
                )
            except YenidenPlanla as yeniden:
                # Bölüm 13.3 — istisna. Adım bütçesinden düşüldü (14.4).
                logger.info("Yeniden planlama istendi: %s", yeniden.sebep)
                self._bildir(f"Plan güncelleniyor: {yeniden.sebep}")
                akan_metin = yeniden.yeni_metin or akan_metin
                yeni_plan = self._plan_iste(akan_metin)
                if yeni_plan is None:
                    return self._rapor(
                        tamamlanan,
                        hata=f"Yeniden planlama başarısız oldu ({yeniden.sebep}).",
                    )
                kuyruk = yeni_plan
                yeniden_planlandi = True
                continue
            except NodeHatasi as hata:
                self._gunluge(
                    "%s HATA: %s" % (parca.ad, hata), time.time() - basla
                )
                return self._rapor(
                    tamamlanan, hata=f"'{parca.ad}' adımında hata: {hata}"
                )
            except Exception as exc:  # noqa: BLE001
                logger.exception("Araç beklenmedik şekilde patladı: %s", parca.ad)
                return self._rapor(
                    tamamlanan,
                    hata=f"'{parca.ad}' adımı beklenmedik şekilde başarısız: {exc}",
                )

            # Denetim bulgusu B-08: zincirde adım çıktısı için tavan
            # yoktu. Büyük çıktı üreten bir Node sonraki adımı ve nihai
            # olarak model bağlamını şişiriyordu. Kırpma SESSİZ DEĞİL:
            # kırpıldığı metnin içinde yazıyor.
            cikti = kirp(cikti, AZAMI_ADIM_CIKTI, "adım çıktısı kırpıldı")
            tamamlanan.append((parca.ad, cikti))
            akan_metin = cikti

        return self._rapor(tamamlanan, yeniden_planlandi=yeniden_planlandi)

    def _parca_calistir(self, parca: object, metin: str, parametreler: dict) -> str:
        """Bölüm 58: Node mu Plugin mi olduğuna göre dallanır."""
        if isinstance(parca, Node):
            return self._node_calistir(parca, metin, parametreler)
        return self._plugin_calistir(parca, metin, parametreler)

    def _plugin_calistir(self, plugin: Plugin, metin: str, parametreler: dict) -> str:
        """
        Plugin ayrı süreçte ÇALIŞMAZ (PLUGIN_YAZMA.md Bölüm 4) — ama
        `baglam.node_calistir` ile çağırdığı Node'lar `_node_calistir`
        üzerinden yine ayrı süreçte çalışır. Sandık orada.
        """
        girdi = NodeGirdi(metin=metin, parametreler=parametreler)
        return plugin.calistir(girdi, self._plugin_baglam(plugin))

    def _plugin_baglam(self, plugin: Plugin) -> PluginBaglam:
        def node_calistir_bridge(ad: str, alt_parametreler: dict) -> str:
            node = self.defter.bul(ad)
            if node is None:
                raise NodeHatasi(
                    f"'{plugin.ad}' plugin'i '{ad}' adında bir Node istedi "
                    "ama böyle bir Node kayıtlı değil."
                )
            return self._node_calistir(node, "", alt_parametreler)

        # Plugin'in kendi ağırlığı yok; hafif modelle konuşur — Plugin
        # zaten orkestrasyon katmanı, ağır işi çağırdığı Node'lar yapar.
        def modele_sor(prompt: str, resimler=None) -> str:
            if resimler:
                return self.model_client.gorsel_sor(
                    prompt, resimler, agirlik=HAFIF
                )
            return self.model_client.send(
                [{"role": "user", "content": prompt}], agirlik=HAFIF
            )

        return PluginBaglam(modele_sor=modele_sor, node_calistir=node_calistir_bridge)

    def _node_calistir(self, node: Node, metin: str, parametreler: dict) -> str:
        """
        Yürütücü varsa Node ayrı süreçte, zaman aşımıyla çalışır (B-01).
        Yoksa doğrudan çağrılır — eski davranış.
        """
        yol = self.defter.yol(node.ad) if self.yurutucu else None
        if self.yurutucu is None or yol is None:
            return node.calistir(
                NodeGirdi(metin=metin, parametreler=parametreler), self._baglam(node)
            )

        sonuc = self.yurutucu.calistir(
            node, yol, metin=metin, parametreler=parametreler
        )
        if sonuc.gecti:
            return sonuc.cikti
        if sonuc.hata_turu == "yeniden_planla":
            raise YenidenPlanla(sonuc.hata, sonuc.cikti)
        if sonuc.hata_turu in ("node_hatasi", "zaman_asimi", "sozlesme"):
            raise NodeHatasi(sonuc.hata)
        raise RuntimeError(sonuc.hata or "Node çalışmadı")

    def _baglam(self, node: Node) -> NodeBaglam:
        """
        Node kendi modelini seçemez: bağlam, Node'un KENDİ ağırlığındaki
        modeli kullanır (Bölüm 15).
        """
        agirlik = AGIR if node.agirlik == AGIR else HAFIF

        def modele_sor(prompt: str, resimler=None) -> str:
            if resimler:
                return self.model_client.gorsel_sor(prompt, resimler, agirlik=agirlik)
            return self.model_client.send(
                [{"role": "user", "content": prompt}], agirlik=agirlik
            )

        return NodeBaglam(modele_sor=modele_sor, kod=self.kod_hizmeti)

    def _gecis_bildir(self, parca: object) -> None:
        """Bölüm 13.4 — geçiş sırasında kullanıcı belirsizlikte bırakılmaz."""
        agirlik = getattr(parca, "agirlik", None)
        ek = f" ({agirlik})" if agirlik else ""
        self._bildir(f"{parca.ad} çalışıyor{ek}...")

    @staticmethod
    def _rapor(
        tamamlanan: List[tuple],
        hata: Optional[str] = None,
        yeniden_planlandi: bool = False,
    ) -> str:
        # Hata yoksa ve tek adım varsa: sadece sonucu ver, gürültü yapma.
        if hata is None and len(tamamlanan) == 1 and not yeniden_planlandi:
            return tamamlanan[0][1]

        parcalar = []
        for sira, (ad, cikti) in enumerate(tamamlanan, start=1):
            parcalar.append(f"[{sira}] {ad}\n{cikti}")

        if hata:
            # Kısmi tamamlanma kısmi olarak raporlanır (Bölüm 14.3):
            # tamamlananlar gizlenmez, atılmaz; "bitti" denmez.
            if parcalar:
                parcalar.insert(0, "İş yarıda kaldı. Tamamlanan adımlar:")
            parcalar.append(f"\nDURDU: {hata}")
        return "\n\n".join(parcalar) if parcalar else (hata or "")


