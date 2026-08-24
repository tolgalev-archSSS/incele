"""
Deneme koşucusu — AYRI SÜREÇTE çalışır, doğrudan çağrılmaz.

Gövde bu dosyayı `python _deneme_kosucu.py '<json>'` diye başlatır.
Denenen Node'un kodu burada çalışır; bu yüzden bu süreç ölürse ya da
takılırsa gövde etkilenmez (çağıran taraf zaman aşımıyla öldürür).

Çıktı: son satırda tek bir JSON nesnesi.
"""

import json
import sys
import time
import traceback
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))


def _yaz(gecti, mesaj="", cikti="", sure=0.0):
    print(json.dumps(
        {"gecti": bool(gecti), "mesaj": mesaj, "cikti": cikti, "sure": sure},
        ensure_ascii=False,
    ))
    sys.exit(0)


def main():
    try:
        istek = json.loads(sys.argv[1])
    except (IndexError, ValueError):
        _yaz(False, "geçersiz deneme isteği")

    node_yolu = Path(istek["node_yolu"])
    kademe = istek["kademe"]
    parametreler = istek.get("parametreler") or {}
    sahte_cevap = istek.get("sahte_cevap", "")

    # --- 1. yükleme ---
    try:
        import importlib.util

        from core.node import Node, NodeBaglam, NodeGirdi, NodeHatasi

        spec = importlib.util.spec_from_file_location(
            "denenen_node_" + node_yolu.stem, node_yolu
        )
        modul = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modul)
    except Exception as exc:
        _yaz(False, "yüklenemedi: %s: %s" % (type(exc).__name__, exc))

    sinif = None
    for ad in dir(modul):
        nesne = getattr(modul, ad)
        if (
            isinstance(nesne, type)
            and issubclass(nesne, Node)
            and nesne is not Node
            and nesne.__module__ == modul.__name__
        ):
            sinif = nesne
            break
    if sinif is None:
        _yaz(False, "dosyada Node sınıfı yok")

    try:
        node = sinif()
    except Exception as exc:
        _yaz(False, "örneklenemedi: %s: %s" % (type(exc).__name__, exc))

    if kademe == "yukle":
        _yaz(True, "yüklendi ve örneklendi", cikti=getattr(node, "ad", ""))

    baglam = NodeBaglam(modele_sor=lambda p: sahte_cevap)

    # --- 2. boş girdi: anlaşılır hata mı, çöküş mü? ---
    if kademe == "bos_girdi":
        if not getattr(node, "parametreler", {}):
            _yaz(True, "parametre almıyor, bu kademe atlandı")
        basla = time.time()
        try:
            node.calistir(NodeGirdi(), baglam)
        except NodeHatasi as hata:
            _yaz(True, "eksik girdide anlaşılır hata: %s" % hata,
                 sure=time.time() - basla)
        except Exception as exc:
            _yaz(
                False,
                "eksik girdide NodeHatasi yerine %s: %s"
                % (type(exc).__name__, exc),
                cikti=traceback.format_exc()[-1500:],
                sure=time.time() - basla,
            )
        _yaz(
            False,
            "eksik girdiyle hata vermedi — zorunlu parametreler "
            "girdi.parametre() ile alınmalı",
            sure=time.time() - basla,
        )

    # --- 3/4. çalıştırma ---
    uydurma = not parametreler
    if uydurma:
        parametreler = {
            ad: "deneme" for ad in getattr(node, "parametreler", {})
        }

    basla = time.time()
    try:
        sonuc = node.calistir(
            NodeGirdi(metin="deneme metni", parametreler=parametreler), baglam
        )
    except NodeHatasi as hata:
        # Uydurma girdiyle NodeHatasi almak BEKLENEN davranıştır: Node
        # girdisini doğruluyor demektir. Bunu başarısızlık saymak,
        # doğru yazılmış Node'u cezalandırmak olurdu. Gerçek girdiyle
        # alınan NodeHatasi ise gerçek bir başarısızlıktır.
        if uydurma:
            _yaz(True, "uydurma girdiyi reddetti (beklenen): %s" % hata,
                 sure=time.time() - basla)
        _yaz(False, "NodeHatasi: %s" % hata, sure=time.time() - basla)
    except Exception as exc:
        _yaz(
            False,
            "%s: %s" % (type(exc).__name__, exc),
            cikti=traceback.format_exc()[-1500:],
            sure=time.time() - basla,
        )

    sure = time.time() - basla
    if not isinstance(sonuc, str):
        _yaz(False, "calistir() metin döndürmedi: %s" % type(sonuc).__name__,
             sure=sure)
    _yaz(True, "çalıştı (%.2f sn)" % sure, cikti=sonuc, sure=sure)


if __name__ == "__main__":
    main()
