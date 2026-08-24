"""
MCP İstemcisi — bağımlılık eklemeden
------------------------------------
Model Context Protocol, dış araç çağırmanın fiilî açık standardı haline
geldi: dosya sistemi, git/GitHub, Postgres, tarayıcı, Slack ve uzun bir
topluluk kuyruğu için hazır sunucular var. Bunları kullanmak, aynı
Node'ları elden yazmaktan çok daha ucuz.

Protokol JSON-RPC 2.0; yerel sunucular neredeyse tamamen stdio üzerinden
konuşur (alt süreç, satır başına bir JSON mesajı). Bu yüzden MCP SDK'sına
ihtiyaç yok — subprocess + json yeterli. Gövdenin iki paketlik
bağımlılık listesi bozulmuyor.

Kapsam dışı (bilinçli): HTTP/SSE taşıması, MCP Prompts, MCP Resources,
bildirim akışı. Bugün yalnızca araç listeleme ve araç çağırma var.
"""

from __future__ import annotations

import json
import logging
import subprocess
import threading
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger("govde")

PROTOKOL = "2024-11-05"
ACILIS_ZAMAN_ASIMI = 20
CAGRI_ZAMAN_ASIMI = 120


class McpHatasi(Exception):
    """Sunucu başlatılamadı, cevap vermedi ya da hata döndürdü."""


@dataclass
class McpArac:
    sunucu: str
    ad: str
    aciklama: str = ""
    sema: Dict[str, Any] = field(default_factory=dict)

    @property
    def tam_ad(self) -> str:
        """Node adı olarak kullanılır; sunucular arası çakışmayı önler."""
        return f"{self.sunucu}_{self.ad}"

    def parametre_aciklamalari(self) -> Dict[str, str]:
        ozellikler = (self.sema or {}).get("properties") or {}
        gerekli = set((self.sema or {}).get("required") or [])
        sonuc = {}
        for ad, tanim in ozellikler.items():
            aciklama = (tanim or {}).get("description") or (tanim or {}).get("type") or ""
            if ad in gerekli:
                aciklama = f"{aciklama} (zorunlu)".strip()
            sonuc[str(ad)] = str(aciklama)
        return sonuc


class McpSunucu:
    """Tek bir MCP sunucusuna açılan alt süreç bağlantısı."""

    def __init__(self, ad: str, komut: List[str], ortam: Optional[dict] = None,
                 dizin: Optional[str] = None):
        self.ad = ad
        self.komut = komut
        self.ortam = ortam
        self.dizin = dizin
        self._surec: Optional[subprocess.Popen] = None
        self._sayac = 0
        self._kilit = threading.Lock()

    # ------------------------------------------------------------------ #

    def baslat(self) -> None:
        if self._surec is not None:
            return
        try:
            self._surec = subprocess.Popen(
                self.komut,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                env=self.ortam,
                cwd=self.dizin,
            )
        except OSError as exc:
            raise McpHatasi(f"'{self.ad}' başlatılamadı: {exc}") from exc

        self._istek(
            "initialize",
            {
                "protocolVersion": PROTOKOL,
                "capabilities": {},
                "clientInfo": {"name": "govde", "version": "1"},
            },
            zaman_asimi=ACILIS_ZAMAN_ASIMI,
        )
        self._bildirim("notifications/initialized")
        logger.info("MCP sunucusu hazır: %s", self.ad)

    def durdur(self) -> None:
        if self._surec is None:
            return
        try:
            self._surec.terminate()
            self._surec.wait(timeout=5)
        except Exception:  # noqa: BLE001
            try:
                self._surec.kill()
            except Exception:  # noqa: BLE001
                pass
        # Boruları açıkça kapat: Popen bunları kendiliğinden kapatmaz ve
        # açık kalan tanıtıcılar uzun oturumlarda birikir (ResourceWarning).
        for boru in (self._surec.stdin, self._surec.stdout, self._surec.stderr):
            try:
                if boru is not None:
                    boru.close()
            except Exception:  # noqa: BLE001
                pass
        self._surec = None

    # ------------------------------------------------------------------ #

    def araclar(self) -> List[McpArac]:
        self.baslat()
        sonuc = self._istek("tools/list", {})
        araclar = []
        for ham in (sonuc or {}).get("tools", []):
            ad = ham.get("name")
            if not ad:
                continue
            araclar.append(
                McpArac(
                    sunucu=self.ad,
                    ad=str(ad),
                    aciklama=str(ham.get("description") or ""),
                    sema=ham.get("inputSchema") or {},
                )
            )
        logger.info("%s: %d araç bulundu", self.ad, len(araclar))
        return araclar

    def cagir(self, arac: str, argumanlar: dict) -> str:
        self.baslat()
        sonuc = self._istek(
            "tools/call", {"name": arac, "arguments": argumanlar or {}},
            zaman_asimi=CAGRI_ZAMAN_ASIMI,
        )
        return self._metne_cevir(sonuc)

    @staticmethod
    def _metne_cevir(sonuc: Any) -> str:
        if not isinstance(sonuc, dict):
            return str(sonuc)
        if sonuc.get("isError"):
            raise McpHatasi(str(sonuc.get("content") or "araç hata döndürdü"))
        parcalar = []
        for parca in sonuc.get("content") or []:
            if not isinstance(parca, dict):
                continue
            if parca.get("type") == "text":
                parcalar.append(str(parca.get("text", "")))
            elif parca.get("type") == "resource":
                kaynak = parca.get("resource") or {}
                parcalar.append(str(kaynak.get("text") or kaynak.get("uri") or ""))
            else:
                parcalar.append(f"[{parca.get('type', 'bilinmeyen')} içerik]")
        return "\n".join(p for p in parcalar if p) or "(boş sonuç)"

    # ------------------------------------------------------------------ #
    # JSON-RPC (satır başına bir mesaj)
    # ------------------------------------------------------------------ #

    def _yaz(self, mesaj: dict) -> None:
        if self._surec is None or self._surec.stdin is None:
            raise McpHatasi(f"'{self.ad}' bağlantısı kapalı.")
        try:
            self._surec.stdin.write(json.dumps(mesaj, ensure_ascii=False) + "\n")
            self._surec.stdin.flush()
        except (OSError, ValueError) as exc:
            raise McpHatasi(f"'{self.ad}' yazılamadı: {exc}") from exc

    def _bildirim(self, yontem: str, parametreler: Optional[dict] = None) -> None:
        self._yaz({"jsonrpc": "2.0", "method": yontem, "params": parametreler or {}})

    def _istek(self, yontem: str, parametreler: dict,
               zaman_asimi: int = CAGRI_ZAMAN_ASIMI) -> Any:
        with self._kilit:
            self._sayac += 1
            kimlik = self._sayac
            self._yaz(
                {"jsonrpc": "2.0", "id": kimlik, "method": yontem, "params": parametreler}
            )
            return self._cevap_bekle(kimlik, zaman_asimi)

    def _cevap_bekle(self, kimlik: int, zaman_asimi: int) -> Any:
        kutu: Dict[str, Any] = {}

        def oku() -> None:
            try:
                while True:
                    satir = self._surec.stdout.readline()
                    if not satir:
                        kutu["hata"] = "sunucu bağlantıyı kapattı"
                        return
                    satir = satir.strip()
                    if not satir:
                        continue
                    try:
                        mesaj = json.loads(satir)
                    except json.JSONDecodeError:
                        # Bazı sunucular stdout'a log basar; yoksay.
                        logger.debug("MCP: JSON olmayan satır atlandı: %r", satir[:120])
                        continue
                    if mesaj.get("id") != kimlik:
                        continue  # başka bir cevap ya da bildirim
                    if "error" in mesaj:
                        kutu["hata"] = str(mesaj["error"])
                    else:
                        kutu["sonuc"] = mesaj.get("result")
                    return
            except Exception as exc:  # noqa: BLE001
                kutu["hata"] = str(exc)

        is_parcasi = threading.Thread(target=oku, daemon=True)
        is_parcasi.start()
        is_parcasi.join(timeout=zaman_asimi)

        if is_parcasi.is_alive():
            raise McpHatasi(f"'{self.ad}' {zaman_asimi} saniyede cevap vermedi.")
        if "hata" in kutu:
            raise McpHatasi(f"'{self.ad}': {kutu['hata']}")
        return kutu.get("sonuc")
