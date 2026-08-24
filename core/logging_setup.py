"""
1. Loglama
----------
Sistemin ilk açılan parçası. Sonraki tüm adımların hataları burada
kaydedilir. Hem konsola hem de dosyaya (govde.log) yazar.

Dosya döndürmelidir: gövde uzun süre kullanıldığında govde.log sınırsız
büyüyecekti.
"""

import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

# Ortam değişkeniyle taşınabilir: testler gerçek bootstrap()'ı
# çağırıyor ve proje klasörüne log bırakıyordu.
VARSAYILAN_LOG = Path(__file__).resolve().parent.parent / "govde.log"


def log_dosyasi() -> Path:
    """
    Yol ÇAĞRI ANINDA çözülür, modül yüklenirken değil: modül seviyesinde
    okunsaydı ortam değişkeni sonradan ayarlandığında geç kalırdı.
    """
    return Path(os.environ.get("GOVDE_LOG_DOSYASI", VARSAYILAN_LOG))


def setup_logging(
    level: int = logging.INFO,
    max_bytes: int = 1024 * 1024,
    backup_count: int = 3,
) -> logging.Logger:
    logger = logging.getLogger("govde")
    logger.setLevel(level)

    if logger.handlers:
        # Zaten kurulmuş, tekrar kurma (çift log satırını önler)
        return logger

    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(fmt)
    logger.addHandler(console_handler)

    # Dosyaya yazılamıyorsa (salt-okunur kurulum, izin sorunu) gövde
    # yine de ayağa kalkmalı — log dosyası bir konfor, ön koşul değil.
    try:
        file_handler = RotatingFileHandler(
            log_dosyasi(), maxBytes=max_bytes, backupCount=backup_count, encoding="utf-8"
        )
        file_handler.setFormatter(fmt)
        logger.addHandler(file_handler)
    except OSError as exc:
        logger.warning("Log dosyası açılamadı (%s). Yalnızca konsola yazılacak.", exc)

    logger.debug("Loglama hazır.")
    return logger


def apply_log_settings(max_bytes: int, backup_count: int) -> None:
    """
    Loglama (adım 1) konfigürasyondan (adım 3) ÖNCE kurulur — sıra
    böyle olmalı, yoksa konfigürasyon hatası loglanamaz. Bu yüzden
    dosya boyutu ayarları konfigürasyon okunduktan sonra, var olan
    handler üzerinde güncellenir.
    """
    logger = logging.getLogger("govde")
    for handler in logger.handlers:
        if isinstance(handler, RotatingFileHandler):
            handler.maxBytes = max_bytes
            handler.backupCount = backup_count
