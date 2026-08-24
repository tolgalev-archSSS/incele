"""
7. Kalıcı Hafıza
-----------------
Bölüm 8'de tarif edilen yapı:

hafiza/
  index.md                    <- hangi klasörde ne var, kısa liste
  donanim_profili.md          <- sabit, tek, ortak

  <proje_adi>/
      guncel_durum.md          <- güncel özet (üzerine yazılır)
      arsiv/
          YYYY-MM-DD_ozet.md

Kural: bir proje = bir klasör, klasör adı = proje adı.
index.md yalnızca "nereye bakılacağını" gösterir, kendi başına bilgi
taşımaz (Bölüm 8.3).

Kapsam dışı (Bölüm 8.5): otomatik proje eşleştirme (NLP vb.), arşiv
arama/özetleme. Bunlar burada yoktur, kasıtlı olarak.
"""

import logging
import os
import re
from datetime import date
from pathlib import Path
from typing import Dict, Optional, Tuple, Union

from .error_handling import MemoryError_, guarded

logger = logging.getLogger("govde")

INDEX_FILENAME = "index.md"
HARDWARE_PROFILE_FILENAME = "donanim_profili.md"
CURRENT_STATE_FILENAME = "guncel_durum.md"
ARCHIVE_DIRNAME = "arsiv"

# Proje adı bir klasör adına dönüşüyor. Doğrulanmazsa "/proje ../../x"
# hafıza klasörünün dışına yazar. Harf/rakam/alt çizgi/tire yeter.
PROJECT_NAME_PATTERN = re.compile(r"^[\w\-]{1,64}$", re.UNICODE)


def is_valid_project_name(name: str) -> bool:
    name = (name or "").strip()
    if not name or name in {".", ".."}:
        return False
    return bool(PROJECT_NAME_PATTERN.match(name))


class PersistentMemory:
    def __init__(self, base_dir: Union[str, Path] = "hafiza"):
        self.base_dir = Path(base_dir)
        self.index_path = self.base_dir / INDEX_FILENAME
        self.hardware_profile_path = self.base_dir / HARDWARE_PROFILE_FILENAME

    # ------------------------------------------------------------------ #
    # Açılış
    # ------------------------------------------------------------------ #

    @guarded("Kalıcı Hafıza", MemoryError_)
    def bootstrap(self) -> None:
        """Klasör ve dosyalar yoksa oluşturur (ilk çalıştırma)."""
        self.base_dir.mkdir(parents=True, exist_ok=True)

        if not self.index_path.exists():
            self.index_path.write_text(
                "# index.md\n# Format: proje_klasoru  -> kısa açıklama\n",
                encoding="utf-8",
            )
            logger.info("index.md oluşturuldu (boş).")

        if not self.hardware_profile_path.exists():
            self.hardware_profile_path.write_text(
                "# Donanım / Ortam Profili\n"
                "# Sabit, nadiren değişen bilgiler buraya yazılır.\n",
                encoding="utf-8",
            )
            logger.info("donanim_profili.md oluşturuldu (boş).")

        logger.info("Kalıcı hafıza hazır — %s", self.base_dir.resolve())

    def read_index(self) -> Dict[str, str]:
        """index.md'yi {proje_klasoru: açıklama} sözlüğü olarak döner."""
        if not self.index_path.exists():
            return {}

        projects: Dict[str, str] = {}
        line_pattern = re.compile(r"^\s*([^\s#][\w\-]*)\s*(?:->|→)\s*(.+)$")

        for line in self.index_path.read_text(encoding="utf-8").splitlines():
            match = line_pattern.match(line)
            if match:
                name, desc = match.group(1), match.group(2).strip()
                projects[name] = desc

        return projects

    def latest_project(self) -> Optional[Tuple[str, str]]:
        """
        En son güncellenen projeyi (isim, açıklama) olarak döner.
        "Geçen sefer nerede kalmıştık" sorusunun cevabı index.md'nin ilk
        satırı değil, guncel_durum.md'si en yakın zamanda yazılmış
        projedir.
        """
        projects = self.read_index()
        candidates = []
        for name, desc in projects.items():
            state = self.base_dir / name / CURRENT_STATE_FILENAME
            if state.exists():
                candidates.append((state.stat().st_mtime, name, desc))
        if not candidates:
            return None
        _, name, desc = max(candidates)
        return name, desc

    def read_hardware_profile(self) -> Optional[str]:
        """
        donanim_profili.md içeriğini döner (Sabit Profil, Bölüm 8.1).
        Dosya yalnızca bootstrap'ta yazılan şablon yorumlarından (# ile
        başlayan satırlar) ibaretse, henüz doldurulmamış demektir ve None
        döner — modele boş bir "profil" gönderilmez.
        """
        if not self.hardware_profile_path.exists():
            return None
        content = self.hardware_profile_path.read_text(encoding="utf-8")
        meaningful = [
            line
            for line in content.splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        return content if meaningful else None

    def read_current_state(self, project: str) -> Optional[str]:
        if not is_valid_project_name(project):
            return None
        path = self.base_dir / project / CURRENT_STATE_FILENAME
        if path.exists():
            return path.read_text(encoding="utf-8")
        return None

    # ------------------------------------------------------------------ #
    # Kapanış
    # ------------------------------------------------------------------ #

    @staticmethod
    def _atomic_write(path, text: str) -> None:
        """
        Önce geçici dosyaya yaz, sonra yerine koy. Yazma sırasında
        program ölürse (elektrik, kill -9) guncel_durum.md yarım kalmaz:
        ya eski hali ya yeni hali durur, arada bir hal olmaz.
        """
        tmp = path.with_name(path.name + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)

    @guarded("Kalıcı Hafıza", MemoryError_)
    def save_session(self, project: str, description: str, summary: str) -> None:
        """
        Var olan proje ise guncel_durum.md üzerine yazılır ve eski özet
        arsiv/ altına taşınır. Yeni proje ise klasör açılır ve index.md'ye
        satır eklenir.
        """
        if not is_valid_project_name(project):
            raise MemoryError_(
                f"Geçersiz proje adı: {project!r}. "
                "Yalnızca harf, rakam, alt çizgi ve tire kullanılabilir."
            )

        project_dir = self.base_dir / project
        archive_dir = project_dir / ARCHIVE_DIRNAME
        state_path = project_dir / CURRENT_STATE_FILENAME

        is_new = not project_dir.exists()
        project_dir.mkdir(parents=True, exist_ok=True)
        archive_dir.mkdir(parents=True, exist_ok=True)

        if state_path.exists():
            old_content = state_path.read_text(encoding="utf-8")
            archive_path = archive_dir / f"{date.today().isoformat()}_ozet.md"
            # aynı gün birden fazla kapanış olursa üzerine yazmasın diye _2, _3...
            counter = 2
            while archive_path.exists():
                archive_path = (
                    archive_dir / f"{date.today().isoformat()}_ozet_{counter}.md"
                )
                counter += 1
            self._atomic_write(archive_path, old_content)
            logger.info("Eski özet arşivlendi: %s", archive_path)

        self._atomic_write(state_path, summary)
        logger.info("Güncel durum yazıldı: %s", state_path)

        if is_new or project not in self.read_index():
            self._append_to_index(project, description)
            logger.info("Proje index.md'ye eklendi: %s", project)

    def _append_to_index(self, project: str, description: str) -> None:
        description = (description or "").strip().replace("\n", " ") or "(açıklama yok)"
        with open(self.index_path, "a", encoding="utf-8") as f:
            f.write(f"{project}        -> {description}\n")
