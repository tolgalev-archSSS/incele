"""
Aider kodlayıcısı — Aider'ı "beyin" değil "el" olarak kullanır.

Aider kendi başına bir ajandır: kendi döngüsü, kendi model yönetimi,
kendi sohbet geçmişi vardır. Bu gövdenin mimarisine ikinci bir kafa
olarak girmesi istenmez. Bu yüzden yalnızca TEK SEFERLİK ve
ETKİLEŞİMSİZ modda çağrılır: bir istek verilir, dosyalar düzenlenir,
süreç biter. Böylece "bir işi başlatır ve bitirir" tanımına uyar.

Aider'dan alınan şeyler: düzenleme biçimi dayanıklılığı (bozuk diff
üretilirse yeniden deneme), repo bağlamı, ve git commit'leri.
Aider'a bırakılmayan şey: hangi işin yapılacağı kararı — o Dispatcher'ın
işidir.

Aider kurulu değilse anlaşılır bir hata verir; gövde çökmez.
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
from typing import List

from ..node import NodeHatasi
from . import KodIstegi, KodSonucu

logger = logging.getLogger("govde")

ZAMAN_ASIMI = 900  # 15 dakika: yerel modelle çok dosyalı iş uzun sürebilir


class AiderKodlayici:
    ad = "aider"

    def duzenle(self, istek: KodIstegi) -> KodSonucu:
        calistirilabilir = shutil.which("aider")
        if not calistirilabilir:
            raise NodeHatasi(
                "aider kurulu değil. 'pip install aider-install && aider-install' "
                "ile kurabilir ya da config.yaml -> kod.kodlayici: ici yapabilirsiniz."
            )

        alan = istek.alan
        model = getattr(istek, "model", None) or os.environ.get("GOVDE_AGIR_MODEL")
        if not model:
            raise NodeHatasi(
                "Aider için ağır model belirlenmedi. /model agir <ad> ile seçin."
            )

        # ÇIKTI KİPİ: aider orijinal dosyaya değil, çalışma klasörüne
        # kopyalanmış hâline dokunur. Orijinal hiç değişmez, git'e hiç
        # bulaşılmaz. YERİNDE kipte kopya yapılmaz, dosyanın kendisi verilir.
        cikti_kipi = getattr(alan, "kip", "cikti") != "yerinde"
        hedefler = []
        for dosya in istek.dosyalar:
            hedefler.append((dosya, alan.kopyala_calismaya(dosya)))

        onceki = set(alan.degisen_dosyalar())

        komut: List[str] = [
            calistirilabilir,
            # Ollama'ya bağlan. 'ollama_chat/' öneki Aider'ın Ollama sohbet
            # uçları için beklediği biçimdir.
            "--model",
            f"ollama_chat/{model}",
            "--message",
            istek.istek,
            "--yes-always",        # etkileşimsiz: onay bekleme
            "--no-stream",
            "--no-check-update",
        ]
        if cikti_kipi:
            # git'e hiç dokunma: ne depo arar, ne commit atar. Güvence
            # git'ten değil, orijinale dokunmamaktan geliyor.
            komut.append("--no-git")
        else:
            # Yerinde kipte commit'i gövde atar (tek yer).
            komut.append("--no-auto-commits")
        for _, yol in hedefler:
            komut += ["--file", str(yol)]

        ortam = dict(os.environ)
        ortam.setdefault("OLLAMA_API_BASE", getattr(istek, "ollama_host", "") or
                         ortam.get("OLLAMA_API_BASE", "http://127.0.0.1:11434"))

        logger.info("aider çağrılıyor: model=%s dosya=%s", model, istek.dosyalar)
        try:
            sonuc = subprocess.run(
                komut,
                cwd=str(alan.calisma_kok()),
                capture_output=True,
                text=True,
                timeout=ZAMAN_ASIMI,
                env=ortam,
            )
        except subprocess.TimeoutExpired as exc:
            raise NodeHatasi(
                f"aider {ZAMAN_ASIMI} saniyede bitmedi, iş yarıda kesildi."
            ) from exc
        except OSError as exc:
            raise NodeHatasi(f"aider çalıştırılamadı: {exc}") from exc

        if sonuc.returncode != 0:
            kuyruk = (sonuc.stderr or sonuc.stdout or "").strip().splitlines()[-5:]
            raise NodeHatasi("aider hata verdi: " + " | ".join(kuyruk))

        if cikti_kipi:
            degisen = [dosya for dosya, _ in hedefler if alan.farkli_mi(dosya)]
            if not degisen:
                return KodSonucu(degisen=[], ozet="aider bir değişiklik yapmadı.")
            return KodSonucu(
                degisen=sorted(degisen),
                ozet=f"aider {len(degisen)} dosyayı düzenledi (çıktı klasörüne).",
            )

        simdi = set(alan.degisen_dosyalar())
        degisen = sorted(simdi - onceki) or sorted(simdi)
        if not degisen:
            return KodSonucu(degisen=[], ozet="aider bir değişiklik yapmadı.")
        return KodSonucu(
            degisen=degisen, ozet=f"aider {len(degisen)} dosyayı düzenledi."
        )
