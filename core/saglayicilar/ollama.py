"""
Ollama sağlayıcısı.

Ollama'ya özgü HER ŞEY bu dosyadadır: uç nokta adresleri, istek
gövdesinin biçimi, akış yanıtının çözümlenmesi, etiket biçimi
('llama3' vs 'llama3:latest'). Gövdenin başka hiçbir dosyası Ollama
kelimesini bilmek zorunda değildir.
"""

from __future__ import annotations

import json
import logging
from typing import List, Optional

import requests

from ..error_handling import HealthCheckError, ModelError
from . import TokenCallback

logger = logging.getLogger("govde")


class OllamaSaglayici:
    ad = "ollama"

    def __init__(self, config):
        self.config = config

    # ------------------------------------------------------------------ #

    def _url(self, yol: str) -> str:
        return f"{self.config.ollama_host.rstrip('/')}{yol}"

    def saglik_kontrolu(self) -> None:
        try:
            response = requests.get(
                self._url("/api/tags"), timeout=self.config.health_timeout
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            raise HealthCheckError(
                f"Modele erişilemiyor ({self.config.ollama_host}). "
                f"Ollama çalışıyor mu? Detay: {exc}"
            ) from exc

    def modeller(self) -> List[str]:
        try:
            response = requests.get(
                self._url("/api/tags"), timeout=self.config.health_timeout
            )
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise ModelError(f"Model listesi alınamadı: {exc}") from exc
        return sorted(
            m.get("name", "") for m in data.get("models", []) if m.get("name")
        )

    # ------------------------------------------------------------------ #

    def sohbet(
        self,
        messages: List[dict],
        model: str,
        stream: bool = False,
        on_token: Optional[TokenCallback] = None,
        zaman_asimi: Optional[int] = None,
    ) -> str:
        stream = bool(stream and on_token)
        payload = {"model": model, "messages": messages, "stream": stream}
        self._baglam_ayari(payload)

        try:
            response = requests.post(
                self._url("/api/chat"),
                json=payload,
                timeout=zaman_asimi or self.config.timeout,
                stream=stream,
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            raise ModelError(f"Modele istek başarısız: {exc}") from exc

        if not stream:
            data = response.json()
            content = data.get("message", {}).get("content")
            if content is None:
                raise ModelError(f"Modelden beklenmeyen yanıt formatı: {data}")
            if not content.strip():
                raise ModelError("Modelden boş yanıt geldi.")
            return content

        return self._akisi_oku(response, on_token)

    def gorsel_sor(
        self,
        prompt: str,
        model: str,
        resimler: List[str],
        zaman_asimi: Optional[int] = None,
    ) -> str:
        """
        Görselli sohbet. Ollama görselleri mesajın `images` alanında
        base64 olarak bekler — prompt metnine gömmek ÇALIŞMAZ.
        """
        return self.sohbet(
            messages=[{"role": "user", "content": prompt, "images": resimler}],
            model=model,
            stream=False,
            zaman_asimi=zaman_asimi,
        )

    def karar(
        self, prompt: str, model: str, zaman_asimi: Optional[int] = None
    ) -> str:
        """
        Karar Modu (Bölüm 11.1). Konuşma geçmişi YOK — tek bir görev
        mesajı. `format: json` ile yapılandırılmış çıktı zorlanır.
        Akış yok: karar parça parça okunmaz, bütün olarak kullanılır.
        """
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "format": "json",
        }
        self._baglam_ayari(payload)
        try:
            response = requests.post(
                self._url("/api/chat"),
                json=payload,
                timeout=zaman_asimi or self.config.timeout,
            )
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise ModelError(f"Karar isteği başarısız: {exc}") from exc

        content = (data.get("message") or {}).get("content", "")
        if not content.strip():
            raise ModelError("Karar Modu boş yanıt döndürdü.")
        return content

    # ------------------------------------------------------------------ #

    def _baglam_ayari(self, payload: dict) -> None:
        """
        Ollama bağlamı varsayılan olarak küçük tutar ve aşan kısmı
        SESSİZCE kırpar. Kod düzenlerken bu, dosyanın yarısını görmeyen
        modelin yarısını silmesi anlamına gelir. Bu yüzden num_ctx
        açıkça gönderilir. 0 ise gönderilmez (motor varsayılanı).
        """
        num_ctx = int(getattr(self.config, "num_ctx", 0) or 0)
        if num_ctx > 0:
            payload.setdefault("options", {})["num_ctx"] = num_ctx

    @staticmethod
    def _akisi_oku(response, on_token: TokenCallback) -> str:
        parts: List[str] = []
        try:
            for line in response.iter_lines(decode_unicode=True):
                if not line:
                    continue
                try:
                    chunk = json.loads(line)
                except json.JSONDecodeError:
                    logger.warning("Akışta çözümlenemeyen satır atlandı: %r", line[:120])
                    continue
                if chunk.get("error"):
                    raise ModelError(f"Model hata döndürdü: {chunk['error']}")
                piece = chunk.get("message", {}).get("content", "")
                if piece:
                    parts.append(piece)
                    on_token(piece)
                if chunk.get("done"):
                    break
        except requests.RequestException as exc:
            raise ModelError(f"Akış kesildi: {exc}") from exc
        finally:
            response.close()

        if not parts:
            raise ModelError("Modelden boş yanıt geldi.")
        return "".join(parts)
