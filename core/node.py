"""
Node Sözleşmesi
----------------
Node: belirli bir işi yapan, küçük ve bağımsız bir kod parçası. Bir
görevi başlatır ve bitirir. Girdi alır, iş yapar, çıktı üretir.

Organ'dan farkı: Organ algılar ve aktarır, karar vermez. Node bir
eylemdir, kendi görevi içinde karar verir. Her ekleme öncesi sorulacak
soru: "bu bir algılama mı, yoksa bir görev mi?"

DEĞİŞMEZ KURAL: Node'lar birbirini çağırmaz, birbirini tanımaz.
Zincirleme yalnızca Dispatcher üzerinden olur:

    Node A ──► çıktı ──► Dispatcher ──► girdi ──► Node B

Bu yüzden bir Node dosyası başka bir Node'u import ETMEZ. Her Node tek
başına test edilebilir olmalıdır.

AĞIRLIK: Node kendi modelini seçmez. `baglam.modele_sor()` her zaman
Node'un kendi ağırlığındaki modeli kullanır — yani 'hafif' işaretli bir
Node isteseydi bile ağır modeli çağıramaz. Ağırlık böylece bir temenni
değil, uygulanan bir kuraldır.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, Optional

HAFIF = "hafif"
AGIR = "agir"

# Node türü — zinciri başlatabilir mi?
PLUGIN = "plugin"   # tek başına çalışabilir: parametreleriyle çağrılır
MOD = "mod"         # tek başına çalışamaz: girdisi hep önceki adımdan gelir



@dataclass
class NodeGirdi:
    """
    Node'a giren şey.

    metin        : kullanıcının isteği ya da zincirdeki bir önceki
                   Node'un çıktısı.
    parametreler : Dispatcher'ın Karar Modu JSON'unda doldurduğu alanlar.
                   Node ne beklediğini `parametreler` sınıf alanında ilan
                   eder; Dispatcher onu doldurur. Böylece her Node'un
                   içinde küçük bir metin ayrıştırıcı olmasına gerek kalmaz.
    """

    metin: str = ""
    parametreler: Dict[str, str] = field(default_factory=dict)

    def parametre(self, ad: str, varsayilan: Optional[str] = None) -> str:
        deger = self.parametreler.get(ad, varsayilan)
        if deger is None:
            raise NodeHatasi(f"Gerekli parametre eksik: '{ad}'")
        return deger


@dataclass
class NodeBaglam:
    """
    Node'un dış dünyaya erişimi. Kasıtlı olarak dardır: Node oturum
    hafızasını görmez, başka Node'ları görmez, gövdenin durumunu
    değiştiremez. Yeni bir yetki, ancak gerçek bir Node ihtiyaç
    duyduğunda eklenir.

    `kod` alanı bu kuralın ilk uygulanışıdır: kod yazan Node diske
    yazmak zorunda olduğu için eklendi, ve yetkinin sınırı
    `core/kod_alani.py` içinde tanımlıdır.
    """

    # modele_sor(prompt, resimler=None): `resimler` base64 kodlanmış
    # görsel listesidir. Görme yeteneği olan bir model gerekir; yoksa
    # model görselleri yok sayar. OCR için ayrı bir kütüphaneye
    # gerek kalmaz — kurulu görme modeli varsa el yazısında da çalışır.
    modele_sor: Callable[..., str]
    proje: Optional[str] = None
    # Kod düzenleme yetkisi. Yalnızca gerçekten ihtiyaç duyan Node'lar
    # (bugün: kod_yaz) kullanır; kod dizini ayarlanmamışsa None'dır.
    kod: Optional[object] = None


class YenidenPlanla(Exception):
    """
    Bir Node, çıktısının planı geçersiz kıldığını anladığında fırlatır
    (Bölüm 13.3). Örnek: hafif bir sınıflandırma Node'u "bu aslında kod
    yazma işiymiş" sonucuna varırsa.

    Bu bir İSTİSNADIR, hedeflenen davranış değildir. Dispatcher yeniden
    planlar ve bu adım da zincir bütçesinden düşülür (Bölüm 14.4) —
    böylece sürekli yeniden planlayarak adım sınırı dolanılamaz.
    """

    def __init__(self, sebep: str, yeni_metin: str = ""):
        super().__init__(sebep)
        self.sebep = sebep
        self.yeni_metin = yeni_metin


class NodeHatasi(Exception):
    """
    Node kendi işini yapamadığında fırlatır. Dispatcher yakalar,
    zinciri durdurur, o ana kadar tamamlananları şeffaf gösterir ve
    hangi adımda hata olduğunu söyler. Node hatayı yutmaz.
    """


class Node:
    # --- kimlik ---
    ad: str = ""
    # Dispatcher'ın prompt'una giren kısım budur: kısa, tek cümle,
    # "ne zaman devreye girer" özeti.
    tetik_ifadesi: str = ""
    # Uzun, insan için açıklama. Dokümantasyon ve log.
    aciklama: str = ""

    # --- ağırlık yönetişimi ---
    agirlik: str = HAFIF
    # Ağırlığın SOMUT gerekçesi. "Güvenli olsun" gibi soyut ifadeler
    # geçersizdir; gerekçe Node'un ne yaptığına dair bir şey söylemelidir.
    # Örnek: "çok adımlı refactoring, birden fazla dosyaya yazma"
    gerekce: str = ""

    # --- Dispatcher'ın dolduracağı alanlar: ad -> ne olduğu ---
    parametreler: Dict[str, str] = {}

    # --- tür ---
    # plugin: tek başına çalışabilir, bir zinciri başlatabilir.
    # mod   : tek başına anlamsızdır, girdisi hep bir önceki adımdan
    #         gelir. Dispatcher bir modu zincirin İLK adımı olarak
    #         seçmez; tetikleyici de doğrudan bir modu gösteremez.
    # Varsayılan plugin'dir: mod olmak bir kısıttır, kısıtı açıkça
    # yazan üstlenir.
    tur: str = PLUGIN

    # --- arayüz ---
    # menu: bu Node hangi menüde bir düğme olarak görünsün.
    #       BOŞSA GÖRÜNMEZ — arayüzde yer almak açıkça istenir, çünkü
    #       her Node'un düğmesi olması gerekmez (satır sayan bir Node
    #       menüde yer kaplar, resim üreten bir Node yer hak eder).
    # etiket: düğmede yazan metin. Boşsa `ad` kullanılır.
    # Bir `mod` menüye konamaz: tek başına çalışamadığı için düğmesi
    # olamaz.
    # menu bir metin ya da metin listesi olabilir. Denetim bulgusu S-06:
    # gerçekten faydalı Node'ların çoğu birden fazla mesleğe hizmet eder
    # ve hepsi tek bir "Araçlar" menüsünde birikirse orası çöplüğe döner.
    # Bir aletin iki tezgahta asılı olması, aleti ikiye bölmekten iyidir.
    menu = ""
    etiket: str = ""

    def calistir(self, girdi: NodeGirdi, baglam: NodeBaglam) -> str:
        """
        İşi yap ve sonucu döndür. Dönen metin ya kullanıcıya gösterilir
        ya da zincirdeki sonraki Node'un girdisi olur.
        Hata durumunda NodeHatasi fırlat — yutma.
        """
        raise NotImplementedError

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Node {self.ad} [{self.agirlik}]>"
