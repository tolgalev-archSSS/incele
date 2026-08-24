"""
4. Sağlık Kontrolü
-------------------
Kullanıcıdan mesaj almadan önce modele erişilebildiği doğrulanır.
Erişilemiyorsa gövde ayağa kalkmaz.

Motora özgü hiçbir şey burada değildir; kontrol sağlayıcıya sorulur.
"""

import logging

from .config import Config
from .error_handling import HealthCheckError, guarded

logger = logging.getLogger("govde")


@guarded("Sağlık Kontrolü", HealthCheckError)
def check_model_health(config: Config, saglayici) -> None:
    saglayici.saglik_kontrolu()
    logger.info(
        "Sağlık kontrolü OK — %s motoruna erişilebiliyor (%s)",
        saglayici.ad,
        config.ollama_host,
    )

    # Erişim yetmez: seçili modellerin gerçekten kurulu olup olmadığına da
    # bakılır. ENGELLEYİCİ DEĞİLDİR — etiket biçimi motordan motora
    # değişebilir; yanlış pozitifle gövdeyi açılmaz hale getirmek yerine
    # erken uyarı yeterli görülmüştür.
    try:
        kurulu = saglayici.modeller()
    except Exception:  # noqa: BLE001
        return

    eksikler = []
    for etiket, ad in (("hafif", config.hafif_model), ("agir", config.agir_model)):
        if not ad:
            continue
        taban = ad.split(":", 1)[0]
        if not any(k == ad or k.split(":", 1)[0] == taban for k in kurulu):
            eksikler.append((etiket, ad))
            logger.warning(
                "'%s' (%s) motorda listelenmiyor. 'ollama pull %s' gerekebilir.",
                ad,
                etiket,
                ad,
            )

    if eksikler:
        # Uyarı yalnızca loga yazılınca satırlar arasında kayboluyordu;
        # kullanıcı yanlış model adıyla çalıştığını fark etmeden deneme
        # yapıyor. Ekrana bas ve KURULU OLANLARI göster.
        print()
        print("UYARI: config.yaml'daki model adları motorda bulunamadı:")
        for etiket, ad in eksikler:
            print("  %-6s %s" % (etiket, ad))
        if kurulu:
            print("\nMotorda kurulu olanlar:")
            for ad in sorted(kurulu):
                print("  %s" % ad)
            print("\nDüzeltmek için: /model hafif <ad>   ya da   /model agir <ad>")
            print("Kalıcı yapmak için: config.yaml -> model.hafif / model.agir")
        else:
            print("\nMotorda hiç model yok. 'ollama pull <ad>' ile indirin.")
        print()
