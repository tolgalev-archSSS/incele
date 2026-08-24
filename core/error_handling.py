"""
2. Hata Yönetimi
-----------------
Gövdenin geri kalan tüm adımları bu hata sınıfları ve yakalama
çerçevesi içinde çalışır. Amaç: tek bir hatanın tüm gövdeyi
çökertmemesi, hatanın loglanıp anlamlı şekilde yukarı taşınmasıdır.

`guarded` artık hangi hata sınıfına sarmalayacağını parametre alır —
böylece alt sınıflar (ConfigError, MemoryError_, ...) gerçekten
kullanılır, hepsi GovdeError'a düzleşmez.
"""

import functools
import logging

logger = logging.getLogger("govde")


class GovdeError(Exception):
    """Gövdeyle ilgili tüm hataların temel sınıfı."""


class ConfigError(GovdeError):
    """Konfigürasyon okunamadığında ya da geçersiz olduğunda fırlatılır."""


class HealthCheckError(GovdeError):
    """Modele erişim sağlanamadığında fırlatılır (açılışı engeller)."""


class ModelError(GovdeError):
    """Model isteği sırasında oluşan hatalar (bağlantı, zaman aşımı vb.)."""


class MemoryError_(GovdeError):
    """Kalıcı hafıza okuma/yazma sırasında oluşan hatalar."""


def guarded(step_name: str, error_cls: type = GovdeError):
    """
    Bir adımı sarmalayan dekoratör. Hata oluşursa loglar ve `error_cls`
    olarak yeniden fırlatır, böylece hatanın hangi adımda olduğu her
    zaman bellidir.

    Not: yalnızca `Exception` yakalanır. `KeyboardInterrupt` bir
    BaseException'dır ve KASITLI olarak buradan geçip gider — kullanıcının
    iptal isteği bir "hata" gibi ele alınmaz, üst katmanda ayrıca yönetilir.
    """

    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except GovdeError:
                raise
            except Exception as exc:  # noqa: BLE001 - kasıtlı geniş yakalama
                logger.exception("[%s] adımında beklenmeyen hata: %s", step_name, exc)
                raise error_cls(f"{step_name} adımı başarısız: {exc}") from exc

        return wrapper

    return decorator
