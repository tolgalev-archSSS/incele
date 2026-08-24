#!/usr/bin/env python3
"""
Ağır Model Karşılaştırması — gerçek Node yazdırarak
------------------------------------------------------
İlk ölçüm (model_olcum.py) hız ve JSON geçerliliğini ölçtü. KALİTEYİ
ölçmedi — ve asıl soru o: hangi model çalışan bir Node yazıyor?

Bu betik gövdenin kendi üretim hattını kullanır: aynı görevi birden
fazla modele yazdırır, üretilen Node'u ayrı süreçte gerçekten
çalıştırır ve sonucu karşılaştırır.

Kullanım (govde klasöründe):
    python3 agir_model_karsilastir.py
    python3 agir_model_karsilastir.py qwen3-coder:30b devstral:latest
"""

import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.config import Config
from core.model_client import ModelClient
from core.node_defteri import NodeDefteri
from core.node_deneme import NodeDenemesi
from core.node_uretim import UretimHatti
from core.node_yazar import NodeYazar

KOK = Path(__file__).resolve().parent

ADAYLAR = [
    "qwen3-coder:30b",
    "qwen2.5-coder:14b",
    "devstral:latest",
    "deepseek-coder-v2:16b",
]

# Üç görev: kolay, orta, zor. Zor olan bilerek bağımlılık gerektiriyor —
# dürüstçe pes etmek de bir başarıdır.
GOREVLER = [
    ("kolay", "bir metindeki kelime sayısını sayan node", "bir iki uc dort bes"),
    ("orta", "bir metindeki en uzun kelimeyi bulan node", "kisa uzunkelimebu orta"),
    ("zor", "bir klasördeki dosyaları boyutlarıyla listeleyen node", "/tmp"),
]


def hatti_kur(nodes_dizini, agir_model):
    cfg = Config.load()
    cfg.agir_model = agir_model
    # Node yazımı ağır modelle yapılır; hafif model bu ölçümde kullanılmaz.
    istemci = ModelClient(cfg)
    return UretimHatti(
        node_yazar=NodeYazar(
            nodes_kok=nodes_dizini,
            model_client=istemci,
            dogrudan=True,
            kurallar_yolu=KOK / "NODE_YAZMA.md",
        ),
        node_defteri=NodeDefteri(),
        deneme=NodeDenemesi(proje_kok=KOK, zaman_asimi=60),
        model_client=istemci,
    )


def bir_gorev(model, istek, ornek):
    with tempfile.TemporaryDirectory() as tmp:
        nodes = Path(tmp) / "nodes"
        nodes.mkdir()
        hat = hatti_kur(nodes, model)

        basla = time.time()
        try:
            hat.basla(istek)
            durum = hat.cevapla({"tekrar": "evet", "ornek": ornek})
            if durum.asama != "onay":
                return {"sonuc": "plan yok", "sure": time.time() - basla, "deneme": 0}
            durum = hat.onayla()
        except Exception as exc:
            return {
                "sonuc": f"hata: {str(exc)[:40]}",
                "sure": time.time() - basla,
                "deneme": 0,
            }

        sure = time.time() - basla
        if not durum.sonuclar:
            return {"sonuc": "üretilmedi", "sure": sure, "deneme": 0}

        s = durum.sonuclar[0]
        kademeler = (
            [k.ad for k in s.deneme_raporu.kademeler if k.gecti]
            if s.deneme_raporu
            else []
        )
        return {
            "sonuc": "ÇALIŞTI" if s.basarili else "olmadı",
            "sure": sure,
            "deneme": s.deneme_sayisi,
            "gercek": "gercek" in kademeler,
            "not": s.mesaj[:60],
            # Sorunlar ekrana basılmıyordu; başarısızlığın SEBEBİNİ
            # görmeden hangi tarafın (model mi kural mı) suçlu olduğu
            # anlaşılmıyor.
            "sorunlar": list(s.sorunlar[:3]),
        }


def main():
    modeller = sys.argv[1:] or ADAYLAR
    print("=" * 74)
    print("AĞIR MODEL KARŞILAŞTIRMASI — gerçek Node yazdırma")
    print("=" * 74)
    print("Her model üç görev alır. Ölçülen: çalışan Node çıktı mı, kaç")
    print("denemede, ne kadar sürede.\n")

    tablo = {}
    for model in modeller:
        print(f"\n{model}")
        tablo[model] = {}
        for etiket, istek, ornek in GOREVLER:
            print(f"  {etiket:6}", end=" ", flush=True)
            r = bir_gorev(model, istek, ornek)
            tablo[model][etiket] = r
            gercek = " (gerçek girdiyle)" if r.get("gercek") else ""
            print(
                f"{r['sonuc']:12} {r['sure']:6.1f} sn  "
                f"{r['deneme']} deneme{gercek}"
            )
            # Neden olmadı? Model yetersiz mi, kurallar mı fazla katı?
            for sorun in r.get("sorunlar", []):
                print(f"         ! {sorun[:88]}")
            if r.get("not") and r["sonuc"] != "ÇALIŞTI":
                print(f"         → {r['not']}")

    print("\n" + "=" * 74)
    print("ÖZET")
    print("=" * 74)
    print(f"{'model':24} {'kolay':>10} {'orta':>10} {'zor':>10} {'toplam sn':>10}")
    for model, sonuc in tablo.items():
        satir = f"{model:24}"
        toplam = 0.0
        for etiket, _, _ in GOREVLER:
            r = sonuc.get(etiket, {})
            isaret = "+" if r.get("sonuc") == "ÇALIŞTI" else "-"
            satir += f" {isaret + ' ' + str(r.get('deneme', 0)):>9}"
            toplam += r.get("sure", 0)
        print(f"{satir} {toplam:9.1f}")

    print("\nOkuma: '+ 1' = ilk denemede çalıştı. '- 3' = üç denemede de olmadı.")
    print("Az deneme + kısa süre + çalışan Node = iyi ağır model.")


if __name__ == "__main__":
    main()
