"""
3. Konfigürasyon
-----------------
Gövdenin ayarlarını (model adresi, model adı, timeout vb.) okur.
Öncelik sırası: ortam değişkenleri > config.yaml > varsayılanlar.

Önemli: `memory_dir` göreli verildiğinde gövdenin kendi klasörüne göre
çözülür, programın çalıştırıldığı dizine (CWD) göre değil. Aksi halde
`python3 govde/main.py` ile başka bir dizinden çalıştıran biri sessizce
ikinci ve boş bir hafıza yaratırdı.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

import yaml

from .ayarlar import Ayarlar
from .error_handling import ConfigError

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.yaml"
DEFAULT_AYARLAR_PATH = PROJECT_ROOT / "ayarlar.yaml"


def _resolve_under_root(value: str) -> Path:
    """Göreli yolları gövdenin kök klasörüne göre çözer."""
    path = Path(value).expanduser()
    return path if path.is_absolute() else (PROJECT_ROOT / path).resolve()


def _as_int(value, field: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"'{field}' bir tamsayı olmalı, alınan: {value!r}") from exc


def _as_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "evet", "on"}


HAFIF = "hafif"
AGIR = "agir"


@dataclass
class Config:
    saglayici: str = "ollama"
    ollama_host: str = "http://localhost:11434"

    # İki rol, iki model (Bölüm 15). Sohbet hafif modelle yapılır (11.1);
    # agir Dispatcher'ı bekler, bugün kullanılmaz ve boş olabilir.
    hafif_model: str = "llama3"
    agir_model: Optional[str] = None

    # Organlar: ad -> açık mı. Varsayılan kapalıdır.
    organlar: Dict[str, bool] = field(default_factory=dict)

    # Dispatcher (Bölüm 12-14). Kapalıysa gövde saf sohbet olarak çalışır.
    dispatcher_acik: bool = True
    azami_adim: int = 5
    aday_sayisi: int = 5
    eylem_fiilleri: List[str] = field(default_factory=list)

    # Kod yazma (bkz. core/kod_alani.py)
    kod_dizini: Optional[Path] = None
    kod_kip: str = "cikti"
    cikti_dizini: Optional[Path] = None
    kodlayici: str = "ici"
    git_zorunlu: bool = True
    azami_dosya_boyutu: int = 400_000

    # MCP sunucuları: ad -> {acik, komut, agirlik, dizin}
    mcp_sunucular: Dict[str, dict] = field(default_factory=dict)
    # Yazma yetkili MCP araçlarına verilen izinler: tam_ad -> bool
    mcp_izinler: Dict[str, bool] = field(default_factory=dict)

    timeout: int = 120
    agir_timeout: int = 600
    health_timeout: int = 5
    stream: bool = True
    num_ctx: int = 16384

    memory_dir: Path = PROJECT_ROOT / "hafiza"
    max_turns: int = 40
    max_chars: int = 12000
    max_summary_chars: int = 4000

    log_max_bytes: int = 1024 * 1024
    log_backup_count: int = 3

    # Node yazımı: True ise /node yaz doğrudan nodes/ altına yazar.
    # False ise nodes/taslak/ altına yazar ve /node onayla ister.
    menu_gizli: List[str] = field(default_factory=list)
    plugin_gorunurluk: Dict[str, dict] = field(default_factory=dict)
    node_dogrudan: bool = True
    node_ayri_surec: bool = True
    node_zaman_asimi: int = 120

    ayarlar_path: Path = DEFAULT_AYARLAR_PATH

    @classmethod
    def load(
        cls,
        path: Path = DEFAULT_CONFIG_PATH,
        ayarlar_path: Path = DEFAULT_AYARLAR_PATH,
    ) -> "Config":
        data = {}
        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = yaml.safe_load(f) or {}
            except yaml.YAMLError as exc:
                raise ConfigError(f"config.yaml okunamadı: {exc}") from exc

        if not isinstance(data, dict):
            raise ConfigError("config.yaml bir sözlük (anahtar: değer) olmalı.")

        # Kullanıcının kendi seçimi (program yazar) config.yaml'ı ezer.
        kullanici = Ayarlar(ayarlar_path).oku()
        model_cfg = {**(data.get("model") or {}), **(kullanici.get("model") or {})}
        organ_cfg = {**(data.get("organlar") or {}), **(kullanici.get("organlar") or {})}
        disp_cfg = {**(data.get("dispatcher") or {}), **(kullanici.get("dispatcher") or {})}
        kod_cfg = {**(data.get("kod") or {}), **(kullanici.get("kod") or {})}
        node_cfg = {**(data.get("node") or {}), **(kullanici.get("node") or {})}
        mcp_cfg = {**(data.get("mcp") or {}), **(kullanici.get("mcp") or {})}
        mcp_sunucular = mcp_cfg.get("sunucular") or {}
        if not isinstance(mcp_sunucular, dict):
            raise ConfigError("'mcp.sunucular' bir sözlük olmalı.")
        mcp_izinler = mcp_cfg.get("izinler") or {}
        kod_dizini = kod_cfg.get("dizin")
        cikti_dizini = kod_cfg.get("cikti_dizini")
        kod_kip = str(kod_cfg.get("kip", cls.kod_kip)).strip().lower()
        if kod_kip not in ("cikti", "yerinde"):
            raise ConfigError(
                f"'kod.kip' değeri '{kod_kip}' geçersiz — 'cikti' ya da 'yerinde'."
            )
        memory_cfg = data.get("memory") or {}
        log_cfg = data.get("log") or {}

        cfg = cls(
            ollama_host=os.environ.get(
                "OLLAMA_HOST", model_cfg.get("host", cls.ollama_host)
            ),
            saglayici=str(model_cfg.get("saglayici", cls.saglayici)),
            hafif_model=os.environ.get(
                "OLLAMA_MODEL", model_cfg.get("hafif") or cls.hafif_model
            ),
            agir_model=model_cfg.get("agir") or None,
            organlar={str(k): _as_bool(v) for k, v in organ_cfg.items()},
            dispatcher_acik=_as_bool(disp_cfg.get("acik", cls.dispatcher_acik)),
            azami_adim=_as_int(disp_cfg.get("azami_adim", cls.azami_adim), "dispatcher.azami_adim"),
            aday_sayisi=_as_int(disp_cfg.get("aday_sayisi", cls.aday_sayisi), "dispatcher.aday_sayisi"),
            eylem_fiilleri=[str(f) for f in (disp_cfg.get("eylem_fiilleri") or [])],
            kod_dizini=(Path(str(kod_dizini)).expanduser() if kod_dizini else None),
            kod_kip=kod_kip,
            cikti_dizini=(
                Path(str(cikti_dizini)).expanduser() if cikti_dizini else None
            ),
            kodlayici=str(kod_cfg.get("kodlayici", cls.kodlayici)),
            git_zorunlu=_as_bool(kod_cfg.get("git_zorunlu", cls.git_zorunlu)),
            azami_dosya_boyutu=_as_int(
                kod_cfg.get("azami_dosya_boyutu", cls.azami_dosya_boyutu),
                "kod.azami_dosya_boyutu",
            ),
            mcp_sunucular={str(k): (v or {}) for k, v in mcp_sunucular.items()},
            mcp_izinler={
                str(k): _as_bool(v) for k, v in (mcp_izinler or {}).items()
            },
            menu_gizli=[str(a) for a in (kullanici.get("menu_gizli") or [])],
            plugin_gorunurluk=dict(kullanici.get("plugin_gorunurluk") or {}),
            node_dogrudan=_as_bool(node_cfg.get("dogrudan", cls.node_dogrudan)),
            node_ayri_surec=_as_bool(
                node_cfg.get("ayri_surec", cls.node_ayri_surec)
            ),
            node_zaman_asimi=_as_int(
                node_cfg.get("zaman_asimi", cls.node_zaman_asimi),
                "node.zaman_asimi",
            ),
            ayarlar_path=Path(ayarlar_path),
            agir_timeout=_as_int(
                model_cfg.get("agir_timeout", cls.agir_timeout), "model.agir_timeout"
            ),
            timeout=_as_int(
                os.environ.get("OLLAMA_TIMEOUT", model_cfg.get("timeout", cls.timeout)),
                "model.timeout",
            ),
            health_timeout=_as_int(
                os.environ.get(
                    "OLLAMA_HEALTH_TIMEOUT",
                    model_cfg.get("health_timeout", cls.health_timeout),
                ),
                "model.health_timeout",
            ),
            stream=_as_bool(
                os.environ.get("OLLAMA_STREAM", model_cfg.get("stream", cls.stream))
            ),
            num_ctx=_as_int(model_cfg.get("num_ctx", cls.num_ctx), "model.num_ctx"),
            memory_dir=_resolve_under_root(
                os.environ.get("GOVDE_MEMORY_DIR", memory_cfg.get("dir", "hafiza"))
            ),
            max_turns=_as_int(
                memory_cfg.get("max_turns", cls.max_turns), "memory.max_turns"
            ),
            max_chars=_as_int(
                memory_cfg.get("max_chars", cls.max_chars), "memory.max_chars"
            ),
            max_summary_chars=_as_int(
                memory_cfg.get("max_summary_chars", cls.max_summary_chars),
                "memory.max_summary_chars",
            ),
            log_max_bytes=_as_int(
                log_cfg.get("max_bytes", cls.log_max_bytes), "log.max_bytes"
            ),
            log_backup_count=_as_int(
                log_cfg.get("backup_count", cls.log_backup_count), "log.backup_count"
            ),
        )

        for name in ("timeout", "health_timeout", "max_turns", "max_chars", "azami_adim", "aday_sayisi"):
            if getattr(cfg, name) <= 0:
                raise ConfigError(f"'{name}' sıfırdan büyük olmalı.")

        return cfg

    # ------------------------------------------------------------------ #
    # Dispatcher bunları hazır bulacak (Bölüm 15) — bugün yalnızca kayıt
    # ------------------------------------------------------------------ #

    def model_for(self, agirlik: str) -> Optional[str]:
        return self.agir_model if agirlik == AGIR else self.hafif_model

    def weight_of(self, ad: str) -> Optional[str]:
        taban = ad.split(":", 1)[0]
        for agirlik, secili in ((HAFIF, self.hafif_model), (AGIR, self.agir_model)):
            if not secili:
                continue
            if secili == ad or secili.split(":", 1)[0] == taban:
                return agirlik
        return None

    def organ_acik(self, ad: str) -> bool:
        return bool(self.organlar.get(ad, False))
