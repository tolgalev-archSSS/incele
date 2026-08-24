"""
Plugin Sözleşmesi
------------------
Plugin: birden fazla parçayı (Node, organ, ayar) bir arada sunan,
kendi kimliği olan paket. Node "bir iş yapar", plugin "bir işi
baştan sona kurar".

    Node    dosya_oku          — tek iş
    Organ   mikrofon           — sürekli dinler
    Plugin  ders_notu_asistani — OCR + özetleme + biçimlendirme,
                                 kendi menüsü ve ayarlarıyla

İKİ AYRI GÖRÜNÜRLÜK
-------------------
Node yalnızca araç menüsünde bir düğme olabilir. Plugin ikisini de
yapabilir:

    arayuz = True   sol paneldeki araç menüsünde düğme
    ust_menu = True üst menüde kendi başlığı

Kullanıcı ikisini ayrı ayrı açıp kapatır: sık kullandığı bir plugin'i
üst menüye alır, ara sıra kullandığını yalnızca araç menüsünde tutar.
Bu tercih `ayarlar.yaml`'da durur — plugin dosyasına dokunulmaz.

MESLEK MENÜLERİ
---------------
`menu` alanı Node'daki ile aynı anlamı taşır: Programcı / Ressam /
Yazar / Araçlar. Plugin birden fazla menüde görünebilir.

YÜKLEME
-------
`pluginler/` klasörü açılışta taranır. Bozuk bir plugin gövdeyi
düşürmez: reddedilir, sebebi kaydedilir, `/plugin` komutunda görünür.
Node'lardaki desenin aynısı.

ÇALIŞTIRMA (Bölüm 58)
----------------------
İki yol vardır, ikisi de Dispatcher'ın zincir mantığını (ayrı süreç,
zaman aşımı, hata raporu) Node'lar için olduğu gibi kullanır:

    1. Menüden elle: kullanıcı düğmeye basar, Dispatcher'a hiç
       uğramadan doğrudan çalışır (bkz. `arayuz/sunucu.py:plugin_calistir`).
    2. Sohbetten doğal dille: `tetik_ifadesi` doluysa Dispatcher, Node
       adaylarıyla aynı havuzda değerlendirir (bkz.
       `dispatcher.py:_adaylar`).

Plugin'in kendisi ayrı süreçte ÇALIŞMAZ — yalnızca `baglam.node_calistir()`
ile çağırdığı Node'lar öyle çalışır. Ağır/üçüncü taraf işi bu yüzden
Plugin'in kendi gövdesine değil, çağırdığı bir Node'a yazılmalı
(bkz. `PLUGIN_YAZMA.md` Bölüm 4).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class PluginBaglam:
    """
    Plugin'in dış dünyaya erişimi. Node'unkinden geniştir çünkü plugin
    birden fazla parçayı yönetir — ama yine de dardır: gövdenin iç
    yapısına erişemez.
    """

    modele_sor: object
    node_calistir: object = None      # node_calistir(ad, parametreler) -> str
    proje: str = ""


class Plugin:
    # --- kimlik ---
    ad: str = ""
    baslik: str = ""              # kullanıcıya görünen ad
    aciklama: str = ""
    surum: str = "1.0"

    # --- dispatcher ---
    # Node'daki ile aynı amaç: Dispatcher'ın doğal dille bu plugin'i
    # bulabilmesi için. Boş bırakılabilir — o zaman plugin yalnızca
    # menüden elle çalıştırılır, sohbetten otomatik tetiklenmez.
    tetik_ifadesi: str = ""

    # --- görünürlük ---
    # menu: hangi meslek menüsünde görünsün (metin ya da liste)
    menu = ""
    # Kullanıcı bunları arayüzden değiştirir; buradakiler VARSAYILANDIR.
    arayuz: bool = True           # araç menüsünde düğme
    ust_menu: bool = False        # üst menüde kendi başlığı

    # Kendi arayüzü (Bölüm 65) — opsiyonel. Doluysa, plugin'in .py
    # dosyasıyla AYNI KLASÖRDE bu adda bir .html dosyası aranır ve
    # aktif edildiğinde popup/modal olarak açılması beklenir. Bu alan
    # bugün yalnızca backend'de taşınıyor (`/api/plugin/arayuz`) —
    # frontend'in popup açması ayrı bir iş, henüz bağlanmadı.
    arayuz_dosyasi: str = ""

    # --- bağımlılıklar ---
    # Bu plugin'in çalışması için gereken Node adları. Eksikse plugin
    # yüklenir ama çalıştırılamaz ve NEYİN eksik olduğu söylenir.
    gerekli_nodelar: List[str] = []

    # --- giriş ---
    parametreler: Dict[str, str] = {}

    def calistir(self, girdi, baglam: PluginBaglam) -> str:
        """
        Plugin'in ana işi. Node'lardan farklı olarak birden fazla adım
        yürütebilir — `baglam.node_calistir` ile kayıtlı Node'ları
        çağırır.
        """
        raise NotImplementedError

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Plugin {self.ad}>"


@dataclass
class PluginKaydi:
    ad: str
    plugin: Plugin
    yol: str = ""
    eksik_nodelar: List[str] = field(default_factory=list)

    @property
    def calisabilir(self) -> bool:
        return not self.eksik_nodelar
