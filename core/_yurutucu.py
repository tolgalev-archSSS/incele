"""
Node yürütücüsü — AYRI SÜREÇTE çalışır, doğrudan çağrılmaz.

Gövde bunu `python _yurutucu.py` diye başlatır ve stdin/stdout üzerinden
konuşur. Denenen Node'un kodu burada çalışır; süreç ölürse ya da
takılırsa gövde etkilenmez (çağıran taraf zaman aşımıyla öldürür).

KÖPRÜ — neden gerekli
----------------------
Node `baglam.modele_sor()` çağırabilir. Model istemcisi ana süreçte
yaşar ve alt sürece kopyalanamaz. Bu yüzden alt süreç modele doğrudan
sormaz: isteği stdout'a yazar, ana süreç modele sorar ve cevabı stdin'e
yazar. Aynısı kod alanı yetkisi için de geçerlidir.

PROTOKOL — her satır tek bir JSON nesnesi
------------------------------------------
    alt -> ana : {"tur": "model", "prompt": "..."}
    ana -> alt : {"cevap": "..."}            ya da {"hata": "..."}
    alt -> ana : {"tur": "kod", "eylem": "...", "args": {...}}
    ana -> alt : {"sonuc": ...}              ya da {"hata": "..."}
    alt -> ana : {"tur": "bitti", "gecti": true, "cikti": "..."}

Sonuç satırı her zaman EN SON satırdır.
"""

import json
import sys
import traceback
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))


def _gonder(nesne):
    sys.stdout.write(json.dumps(nesne, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _sor(nesne):
    """Ana sürece bir istek yollar ve cevabını bekler."""
    _gonder(nesne)
    satir = sys.stdin.readline()
    if not satir:
        raise RuntimeError("ana süreçle bağlantı koptu")
    cevap = json.loads(satir)
    if "hata" in cevap:
        raise RuntimeError(cevap["hata"])
    return cevap


def _bitir(gecti, cikti="", hata="", tur=""):
    _gonder({"tur": "bitti", "gecti": bool(gecti), "cikti": cikti,
             "hata": hata, "hata_turu": tur})
    sys.exit(0)


class KodKopru:
    """Kod alanı yetkisini ana sürece devreder."""

    def __getattr__(self, ad):
        def cagir(*args, **kwargs):
            return _sor(
                {"tur": "kod", "eylem": ad, "args": list(args), "kwargs": kwargs}
            )["sonuc"]

        return cagir


def main():
    try:
        istek = json.loads(sys.argv[1])
    except (IndexError, ValueError):
        _bitir(False, hata="geçersiz yürütme isteği")

    node_yolu = Path(istek["node_yolu"])
    node_adi = istek.get("node_adi", "")
    metin = istek.get("metin", "")
    parametreler = istek.get("parametreler") or {}
    kod_var = bool(istek.get("kod_var"))

    try:
        import importlib.util

        from core.node import Node, NodeBaglam, NodeGirdi, NodeHatasi, YenidenPlanla

        spec = importlib.util.spec_from_file_location(
            "yurutulen_" + node_yolu.stem, node_yolu
        )
        modul = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modul)
    except Exception as exc:
        _bitir(False, hata="Node yüklenemedi: %s: %s" % (type(exc).__name__, exc),
               tur="yukleme")

    sinif = None
    for ad in dir(modul):
        nesne = getattr(modul, ad)
        if (
            isinstance(nesne, type)
            and issubclass(nesne, Node)
            and nesne is not Node
            and nesne.__module__ == modul.__name__
            and (not node_adi or getattr(nesne, "ad", "") == node_adi)
        ):
            sinif = nesne
            break
    if sinif is None:
        _bitir(False, hata="dosyada '%s' Node'u bulunamadı" % node_adi, tur="yukleme")

    baglam = NodeBaglam(
        modele_sor=lambda p, resimler=None: _sor(
            {"tur": "model", "prompt": p, "resimler": resimler or []}
        )["cevap"],
        proje=istek.get("proje"),
        kod=KodKopru() if kod_var else None,
    )

    try:
        sonuc = sinif().calistir(
            NodeGirdi(metin=metin, parametreler=parametreler), baglam
        )
    except YenidenPlanla as yeniden:
        _gonder(
            {
                "tur": "bitti",
                "gecti": False,
                "hata": str(yeniden.sebep),
                "hata_turu": "yeniden_planla",
                "cikti": getattr(yeniden, "yeni_metin", "") or "",
            }
        )
        sys.exit(0)
    except NodeHatasi as hata:
        _bitir(False, hata=str(hata), tur="node_hatasi")
    except Exception as exc:
        _bitir(
            False,
            cikti=traceback.format_exc()[-1500:],
            hata="%s: %s" % (type(exc).__name__, exc),
            tur="beklenmedik",
        )

    if not isinstance(sonuc, str):
        _bitir(False, hata="calistir() metin döndürmedi: %s" % type(sonuc).__name__,
               tur="sozlesme")
    _bitir(True, cikti=sonuc)


if __name__ == "__main__":
    main()
