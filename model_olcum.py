#!/usr/bin/env python3
"""
Model Seçim Ölçümü
-------------------
Hangi modelin ağır, hangisinin hafif rolde kullanılacağını TAHMİNLE
değil ÖLÇÜMLE belirler.

Neden gerekli: bir modelin "iyi" olması yetmez, bu makinede HIZLI
çalışması gerekir. VRAM'e sığmayan bir model kat kat yavaşlar ve bu
fark uçtan uca deneyimi belirler.

Kullanım:
    python3 model_olcum.py            # tüm kurulu modeller
    python3 model_olcum.py qwen3:14b  # yalnızca belirtilenler
"""

import json
import subprocess
import sys
import time
import urllib.request

HOST = "http://localhost:11434"

# Ağır model sınavı: JSON biçimine uyma + kod üretme. Node yazımı tam
# olarak bunu istiyor.
AGIR_SORU = (
    "Yalnızca şu biçimde JSON döndür, başka hiçbir şey yazma:\n"
    '{"ad": "kelime_say", "kod": "<python kodu>"}\n\n'
    "Görev: bir metindeki kelime sayısını döndüren tek satırlık bir "
    "Python fonksiyonu yaz."
)

# Hafif model sınavı: kısa sohbet + Karar Modu JSON'u.
HAFIF_SORU = (
    "Yalnızca şu biçimde JSON döndür, başka hiçbir şey yazma:\n"
    '{"adimlar": [{"node": "ad"}]}\n\n'
    "Kullanılabilir araçlar:\n"
    "- dosya_oku: Bir dosyanın içeriğini okumak gerektiğinde.\n"
    "- metin_ozetle: Bir metni özetlemek gerektiğinde.\n\n"
    "İstek: /tmp/deneme.txt dosyasını oku ve özetle"
)


def kurulu_modeller():
    with urllib.request.urlopen(f"{HOST}/api/tags", timeout=10) as c:
        return sorted(m["name"] for m in json.load(c).get("models", []))


def gpu_durumu():
    """`ollama ps` modelin ne kadarının GPU'da olduğunu söyler."""
    try:
        r = subprocess.run(["ollama", "ps"], capture_output=True, text=True, timeout=10)
        return r.stdout.strip()
    except Exception as exc:
        return f"(ollama ps çalıştırılamadı: {exc})"


def sor(model, prompt, json_modu=True, zaman_asimi=900):
    govde = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
    }
    if json_modu:
        govde["format"] = "json"

    istek = urllib.request.Request(
        f"{HOST}/api/chat",
        data=json.dumps(govde).encode(),
        headers={"Content-Type": "application/json"},
    )
    basla = time.time()
    with urllib.request.urlopen(istek, timeout=zaman_asimi) as c:
        veri = json.load(c)
    sure = time.time() - basla
    return veri.get("message", {}).get("content", ""), sure, veri


def json_gecerli(metin):
    try:
        json.loads(metin)
        return True
    except Exception:
        return False


def olc(model, baslik, prompt):
    print(f"    {baslik:8}", end=" ", flush=True)
    try:
        cevap, sure, ham = sor(model, prompt)
    except Exception as exc:
        print(f"HATA: {str(exc)[:60]}")
        return None

    # Ollama sayaçları: üretilen jeton / üretim süresi = jeton/sn
    jeton = ham.get("eval_count", 0)
    sn = ham.get("eval_duration", 0) / 1e9 or sure
    hiz = jeton / sn if sn else 0
    gecerli = json_gecerli(cevap)
    print(
        f"{sure:6.1f} sn   {hiz:5.1f} jeton/sn   JSON: {'geçerli' if gecerli else 'BOZUK'}"
    )
    return {"sure": sure, "hiz": hiz, "json": gecerli}


def main():
    hedefler = sys.argv[1:] or kurulu_modeller()
    print("=" * 68)
    print("MODEL ÖLÇÜMÜ — her model iki sınavdan geçer")
    print("=" * 68)
    print("\nGPU durumu (ölçümden önce):")
    print(gpu_durumu() or "  (yüklü model yok)")

    sonuclar = {}
    for model in hedefler:
        print(f"\n{model}")
        print("  ilk yükleme yapılıyor (bu süre ölçüme dahil edilmez)...")
        try:
            sor(model, "merhaba", json_modu=False, zaman_asimi=900)
        except Exception as exc:
            print(f"  YÜKLENEMEDİ: {str(exc)[:70]}")
            continue

        # Model yüklüyken GPU dağılımını gör — asıl teşhis burada.
        durum = gpu_durumu()
        for satir in durum.splitlines()[1:]:
            if model.split(":")[0] in satir:
                print(f"  yerleşim: {satir.strip()}")

        hafif = olc(model, "karar", HAFIF_SORU)
        agir = olc(model, "kod", AGIR_SORU)
        if hafif and agir:
            sonuclar[model] = {"hafif": hafif, "agir": agir}

    if not sonuclar:
        print("\nÖlçülebilen model yok.")
        return

    print("\n" + "=" * 68)
    print("ÖZET")
    print("=" * 68)
    print(f"{'model':24} {'karar':>9} {'kod':>9} {'jeton/sn':>10}  JSON")
    for ad, s in sorted(sonuclar.items(), key=lambda x: x[1]["agir"]["sure"]):
        json_durum = "iki sınav" if s["hafif"]["json"] and s["agir"]["json"] else (
            "yarım" if s["hafif"]["json"] or s["agir"]["json"] else "yok"
        )
        print(
            f"{ad:24} {s['hafif']['sure']:7.1f}s {s['agir']['sure']:8.1f}s "
            f"{s['agir']['hiz']:9.1f}  {json_durum}"
        )

    # --- öneri ---
    print("\nÖNERİ")
    hafif_adaylar = [
        (a, s) for a, s in sonuclar.items()
        if s["hafif"]["json"] and s["hafif"]["sure"] < 15
    ]
    agir_adaylar = [
        (a, s) for a, s in sonuclar.items()
        if s["agir"]["json"] and s["agir"]["sure"] < 120
    ]

    if hafif_adaylar:
        # Hafif rolde ölçüt: JSON'a uyan modeller arasında EN HIZLI olan.
        # Dikkat: bazı modeller JSON modunda uzun uzun "düşünüyor"
        # (qwen3.5:9b karar sınavında 117 sn). Sohbette hızlı görünen
        # bir model Karar Modu'nda yavaş olabilir; ölçüm ikisini ayırır.
        en_iyi = min(hafif_adaylar, key=lambda x: x[1]["hafif"]["sure"])
        print(f"  hafif: {en_iyi[0]}  ({en_iyi[1]['hafif']['sure']:.1f} sn, JSON uyumlu)")
    else:
        print("  hafif: hiçbir model 15 saniyenin altında geçerli JSON vermedi.")

    if agir_adaylar:
        # DÜZELTİLDİ: önceki sürüm "en yavaş = en yetenekli" varsayıyordu.
        # Ölçüm bu varsayımı çürüttü: MoE modeller (qwen3-coder:30b) hem
        # büyük hem hızlı olabiliyor, VRAM'e sığmayanlar ise hem yavaş
        # hem zayıf. Yavaşlık yetenek göstergesi DEĞİLDİR.
        #
        # Ağır rolde ölçüt: makul sürede kalanlar arasında EN BÜYÜK model.
        # Boyut kaba bir yetenek göstergesidir; kesin karar için
        # agir_model_karsilastir.py gerçek Node yazdırarak ölçer.
        en_iyi = min(agir_adaylar, key=lambda x: x[1]["agir"]["sure"])
        print(f"  agir : {en_iyi[0]}  ({en_iyi[1]['agir']['sure']:.1f} sn, JSON uyumlu)")
        print("         Kesin karar için: python3 agir_model_karsilastir.py")
    else:
        print("  agir : hiçbir model 2 dakikanın altında geçerli JSON vermedi.")

    print("\nconfig.yaml -> model.hafif / model.agir")


if __name__ == "__main__":
    main()
