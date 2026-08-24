"""
8. Giriş/Çıkış Arayüzü (I/O)
------------------------------
Tüm hazırlıklar (1-7) tamamlandıktan sonra devreye girer.
Şu an tek arayüz: terminal (stdin/stdout).

Bu dosya YALNIZCA terminaldir. Gövdenin akışı `core/pipeline.py`
içindedir (Bölüm 1); buradaki her şey "kullanıcıya nasıl gösterilir,\nkullanıcıdan nasıl alınır" sorusunun cevabıdır.

Bölüm 8.4 - Açılış/Kapanış:
    Açılışta index.md okunur, kullanıcıya en son kaldığı proje sorulur.
    Kapanışta (çıkış komutu, Ctrl+C ya da beklenmedik hata) oturum
    özetlenir ve kaydedilir — kapanış yolu ne olursa olsun.
"""

import io as _io
import logging
import re
import sys
from contextlib import redirect_stdout
from datetime import datetime

from .ayarlar import Ayarlar
from .girdi import KAYIT as ORGAN_KAYIT
from .girdi import GirdiKapisi, defterden_organ, organ_olustur
from .node_defteri import NodeDefteri
from .parametre import menuleri_coz
from .persistent_memory import PersistentMemory, is_valid_project_name
from .pipeline import Cancelled, Pipeline
from .session_memory import SessionMemory

logger = logging.getLogger("govde")

EXIT_COMMANDS = {"/exit", "/quit", "/çıkış", "/cikis", "exit", "quit"}
SKIP_TOKENS = {"/atla", "atla", "-"}

HELP_TEXT = """Komutlar:
  /proje <isim>   projeye geç ya da yeni proje aç
  /projeler       kayıtlı projeleri listele
  /durum          aktif proje ve bağlam penceresi bilgisi
  /model              kurulu modelleri ve seçili rolleri göster
  /model olc          tüm modelleri ölç, rol öner, güncelle
  /model hafif <ad>   sohbet/karar modelini kalıcı olarak seç
  /model agir <ad>    ağır işler modelini kalıcı olarak seç
  /node               kayıtlı Node'ları ve reddedilenleri göster
  /node yaz <istek>   ağır modele Node TASLAĞI yazdır (onay ister)
  /node yukle <ad>    gelen kutusundaki Node'u ya da .zip'i kur
  /node yukle <ad> guncelle   eskisini arşivleyip yenisini kur
  /node paketle <ad>  Node'u paylaşılabilir .zip yap
  /node kaldir <ad>   kurulu Node'u gelen kutusuna geri al
  /node kurulu        kurulu Node'ları künyeleriyle listele
  /node taslak        taslakları ve denetim sonucunu göster
  /node onayla <ad>   taslağı onayla (bir sonraki açılışta devreye girer)
  /mcp                MCP sunucuları ve araç izinleri
  /mcp izin <arac>    yazma yetkili MCP aracına izin ver
  /tetik              kullanıcı tetikleyicilerini göster
  /kod                kod dizini ve uygulayıcı ayarları
  /kod dizin <yol>    kaynak dizini ayarla (kalıcı)
  /kod cikti <yol>    çıktı dizinini ayarla (kalıcı)
  /kod kip cikti|yerinde   çıktıya mı yazsın, yerinde mi düzenlesin
  /arayuz             tarayıcı arayüzünü aç
  /plugin             kurulu plugin'leri listele
  /plugin <ad> [...]  bir plugin'i elle çalıştır (terminalden de olur)
  /organ              organları listele
  /kabul              kabul/ klasörünü tara — dışarıda yazılan bir
                      Node/Plugin/Organ dosyasının türünü kendisi bulsun
  /organ <ad> ac|kapa organı aç/kapat (kalıcı)
  /yardim         bu liste
  /exit           kaydederek çık

Notlar:
  - Cevap gelirken Ctrl+C: yalnızca o isteği iptal eder, program kapanmaz.
  - Girdi beklerken Ctrl+C: kaydederek çıkar.
  - Var olan bir projenin adını komutsuz yazmak da o projeye geçer.
"""


class IOInterface:
    def __init__(
        self,
        pipeline: Pipeline,
        session_memory: SessionMemory,
        persistent_memory: PersistentMemory,
        max_summary_chars: int = 4000,
        config=None,
        girdi_kapisi=None,
        node_defteri=None,
        node_yazar=None,
        node_paketleyici=None,
        uretim_hatti=None,
        gunluk=None,
        node_yurutucu=None,
        olay_akisi=None,
        parca_defteri=None,
        mcp_koprusu=None,
        tetik_defteri=None,
        kod_hizmeti=None,
    ):
        self.pipeline = pipeline
        self.session_memory = session_memory
        self.persistent_memory = persistent_memory
        self.max_summary_chars = max_summary_chars
        self.config = config
        # Girdi kapısı (Bölüm 17.3). Organ yoksa devre dışı kalır ve
        # okuma bugünkü gibi doğrudan terminalden yapılır.
        self.girdi_kapisi = girdi_kapisi or GirdiKapisi()
        self.node_defteri = node_defteri
        self.node_yazar = node_yazar
        self.node_paketleyici = node_paketleyici
        self.uretim_hatti = uretim_hatti
        self.gunluk = gunluk
        self.node_yurutucu = node_yurutucu
        self.olay_akisi = olay_akisi
        self.parca_defteri = parca_defteri
        self.mcp_koprusu = mcp_koprusu
        self.tetik_defteri = tetik_defteri
        self._arayuz = None
        self.kod_hizmeti = kod_hizmeti
        self.active_project: str | None = None
        self._consecutive_errors = 0

    # ------------------------------------------------------------------ #
    # Açılış
    # ------------------------------------------------------------------ #

    def _load_hardware_profile(self) -> None:
        """Sabit Profil (Bölüm 8.1) modelin bağlamına eklenir — nadiren\ndeğişir, her oturumda aynı şekilde taşınır."""
        profile = self.persistent_memory.read_hardware_profile()
        if profile:
            self.session_memory.add_system(f"[Donanım/Ortam Profili]\n{profile}")

    def _trim_summary(self, text: str) -> str:
        """
        Önceki oturum özeti ham döküm olduğu için büyük olabilir. Modele
        taşınırken sonu (en yeni kısmı) alınır — dosyanın kendisi
        kırpılmaz, yalnızca bağlama giren kısım sınırlanır.
        """
        if len(text) <= self.max_summary_chars:
            return text
        return "(...özetin başı kırpıldı...)\n" + text[-self.max_summary_chars :]

    def _select_project(self, project_name: str) -> None:
        """
        Bir projeyi aktif yapar. Proje daha önce var olan bir projeyse,
        guncel_durum.md içeriği modele bağlam olarak eklenir (Bölüm 8.4'ün
        açılış akışının asıl amacı: modelin de kaldığı yerden devam
        edebilmesi, yalnızca kullanıcının bunu görmesi değil).
        Proje daha önce yoksa, yalnızca aktif proje olarak işaretlenir;
        klasörü kapanışta (save_session) oluşturulur (Bölüm 8.4 - Yeni proje).
        """
        if not is_valid_project_name(project_name):
            print(
                "Gövde: geçersiz proje adı. Proje adı bir klasör adına dönüşüyor; "
                "yalnızca harf, rakam, alt çizgi ve tire kullanılabilir.\n"
            )
            return

        self.active_project = project_name
        state = self.persistent_memory.read_current_state(project_name)
        if state:
            self.session_memory.add_system(
                f"[Önceki oturum özeti - '{project_name}']\n{self._trim_summary(state)}"
            )
            print(
                f"Gövde: '{project_name}' projesi seçildi, önceki oturum "
                "bağlama eklendi. Devam edebiliriz.\n"
            )
        else:
            print(
                f"Gövde: '{project_name}' yeni bir proje olarak işaretlendi. "
                "Devam edebiliriz.\n"
            )

    def greet(self) -> None:
        projects = self.persistent_memory.read_index()
        print(
            "Gövde hazır. Komutlar için /yardim, çıkmak için /exit.\n"
        )

        if not projects:
            print("(Henüz kayıtlı bir proje yok. /proje <isim> ile açabilirsiniz.)\n")
            return

        self._print_projects()

        # "Geçen sefer nerede kalmıştık" = en son güncellenen proje,
        # index.md'nin ilk satırı değil.
        latest = self.persistent_memory.latest_project()
        if not latest:
            print()
            return

        candidate, _ = latest
        state = self.persistent_memory.read_current_state(candidate) or ""
        last_line = ""
        for line in reversed(state.strip().splitlines()):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            # Ham dökümdeki "**Kullanıcı:** ..." önekini kullanıcıya gösterme.
            last_line = re.sub(r"^\*\*[^*]+:\*\*\s*", "", line)
            break

        print(
            f"\nGeçen sefer '{candidate}' projesinde kalmıştık"
            + (f": \"{last_line[:120]}\"" if last_line else "")
            + f". Devam etmek için: /proje {candidate}\n"
        )

    def _print_projects(self) -> None:
        projects = self.persistent_memory.read_index()
        if not projects:
            print("(Kayıtlı proje yok.)\n")
            return
        print("Kayıtlı projeler:")
        for name, desc in projects.items():
            print(f"  - {name}: {desc}")

    # ------------------------------------------------------------------ #
    # Ana döngü
    # ------------------------------------------------------------------ #

    def run(self) -> None:
        try:
            # Açılış adımları da kapsam içinde: karşılama sırasında Ctrl+C
            # gelirse bile kapanış yolu tektir.
            self._load_hardware_profile()
            self.greet()
            self.girdi_kapisi.baslat()
            self._loop()
        finally:
            self.girdi_kapisi.durdur()
            if self.gunluk:
                self.gunluk.kapat()
            if self._arayuz is not None:
                self._arayuz.durdur()
            # Kapanış yolu ne olursa olsun (çıkış komutu, Ctrl+C,
            # beklenmedik hata) oturum kaydedilir.
            self._shutdown()

    def _loop(self) -> None:
        while True:
            try:
                user_input = self.girdi_kapisi.al(self._terminalden_oku)
            except (EOFError, KeyboardInterrupt):
                # Girdi beklerken Ctrl+C / EOF -> çıkış.
                print()
                return
            if user_input is None:
                print()
                return
            user_input = user_input.strip()

            if not user_input:
                continue

            if user_input.lower() in EXIT_COMMANDS:
                return

            if self._handle_command(user_input):
                continue

            self._ask_model(user_input)

    @staticmethod
    def _terminalden_oku() -> str:
        return input("Siz: ")

    def _gunluge(self, tur: str, metin: str) -> None:
        if not self.gunluk:
            return
        getattr(self.gunluk, tur, self.gunluk.olay)(metin)

    def komut_calistir_ve_yakala(self, mesaj: str) -> str | None:
        """
        Tarayıcı sohbetinden gelen bir mesaj `/` ile başlıyorsa komut
        olarak çalıştırır, terminale basılacak çıktıyı yakalayıp metin
        olarak döner. Komut değilse (ya da tanınmayan bir `/...` ise)
        `None` döner — o zaman mesaj normal sohbete düşer.

        Bu köprü olmadan `Arayuz.sohbet()` doğrudan `pipeline.handle()`e
        gidiyordu — `/plugin`, `/kabul`, `/organ` gibi TÜM komutlar
        tarayıcı sohbetinde çalışmıyor, modele düz metin olarak
        gidiyordu. Terminal ile tarayıcı arasındaki bu fark hiç
        sınanmamıştı, gerçek kullanımda bulundu.
        """
        temiz = mesaj.strip()
        if not temiz.startswith("/"):
            return None
        if temiz.lower() in EXIT_COMMANDS:
            return "Tarayıcıdan çıkış yapılamaz — terminali kapat ya da Ctrl+C kullan."

        yakalanan = _io.StringIO()
        with redirect_stdout(yakalanan):
            islendi = self._handle_command(temiz)
        cikti = yakalanan.getvalue().strip()
        if not islendi:
            return None
        return cikti or "(komut çalıştı, çıktı yok)"

    def _handle_command(self, user_input: str) -> bool:
        """Komut işlendiyse True döner (mesaj modele gitmez)."""
        parts = user_input.split(maxsplit=1)
        head = parts[0].lower()
        # Yalnızca gerçek komutlar kaydedilir. "/tmp/dosya.txt oku" gibi
        # bir mesaj `/` ile başlıyor diye komut sayılıyordu; hem yanlış
        # etiketleniyor hem de mesaj olarak ikinci kez kaydediliyordu.
        if self.gunluk and re.fullmatch(r"/[a-zçğıöşü]+", head):
            self.gunluk.komut(user_input)

        if self._kabuk_komutu_mu(user_input):
            # Kabuk komutları gövdeye yazılınca model uzun uzun
            # "erişemem" diye açıklıyordu. Kullanıcı çoğu zaman yanlış
            # pencereye yazmıştır; kısa ve doğru yönlendirme yeter.
            print("Gövde: bu bir kabuk komutu, terminale yazmalısınız.")
            print("       Gövde içinden dosya okumak için: dosyayı oku <yol>\n")
            return True

        if head in {"/yardim", "/yardım", "/help", "/?"}:
            print(HELP_TEXT)
            return True

        if head in {"/projeler", "/liste"}:
            self._print_projects()
            print()
            return True

        if head == "/durum":
            self._print_status()
            return True

        if head == "/model":
            arg = parts[1].strip() if len(parts) > 1 else ""
            if arg.split()[0:1] in (["olc"], ["ölç"], ["test"]):
                self._model_olc(" ".join(arg.split()[1:]))
            else:
                self._handle_model_command(arg)
            return True

        if head == "/kod":
            self._handle_kod_command(parts[1].strip() if len(parts) > 1 else "")
            return True

        if head == "/tetik":
            self._handle_tetik_command()
            return True

        if head == "/node":
            self._handle_node_command(parts[1].strip() if len(parts) > 1 else "")
            return True

        if head == "/mcp":
            self._handle_mcp_command(parts[1].strip() if len(parts) > 1 else "")
            return True

        if head in ("/arayuz", "/arayüz"):
            self._handle_arayuz()
            return True

        if head == "/organ":
            self._handle_organ_command(parts[1].strip() if len(parts) > 1 else "")
            return True

        if head == "/kabul":
            self._handle_kabul_command()
            return True

        if head == "/plugin":
            self._handle_plugin_command(parts[1].strip() if len(parts) > 1 else "")
            return True

        if head == "/proje":
            if len(parts) < 2 or not parts[1].strip():
                print("Gövde: kullanım -> /proje <isim>\n")
            else:
                self._select_project(parts[1].strip())
            return True

        # Yalnızca harflerden oluşan tek kelimelik "/xxx" bir komut adayıdır.
        # "/tmp/deneme.txt" gibi bir dosya yolu komut sanılmamalı.
        if re.fullmatch(r"/[a-zçğıöşü]+", head):
            print("Gövde: bilinmeyen komut '%s'. /yardim yazabilirsiniz.\n" % parts[0])
            return True

        # Kullanıcı var olan bir proje adını doğrudan yazdıysa aktif projeyi seç
        # (basit isim eşleşmesi, Bölüm 8.5'e göre akıllı bir eşleştirme kasıtlı
        # olarak burada yok).
        if user_input in self.persistent_memory.read_index():
            self._select_project(user_input)
            return True

        return False

    KABUK_KOMUTLARI = {
        "ls", "cat", "cd", "pwd", "rm", "cp", "mv", "mkdir", "touch",
        "grep", "find", "chmod", "sudo", "git", "pip", "python3", "curl",
        "wget", "tail", "head", "nano", "vim", "echo", "export", "source",
    }

    @classmethod
    def _kabuk_komutu_mu(cls, metin: str) -> bool:
        parcalar = (metin or "").strip().split()
        if not parcalar or parcalar[0] not in cls.KABUK_KOMUTLARI:
            return False
        # "git bana yardım et" gibi bir cümle komut değildir: gerçek
        # komutlar ya tek kelimedir ya da yol/bayrak içerir.
        if len(parcalar) == 1:
            return True
        ikinci = parcalar[1]
        return (
            ikinci.startswith("-")
            or "/" in ikinci
            or "." in ikinci
            or "*" in ikinci
        )

    def _print_status(self) -> None:
        s = self.session_memory.stats()
        print(f"Aktif proje : {self.active_project or '(seçilmedi)'}")
        aktif = self.pipeline.model_client.active
        print(f"Aktif model : {aktif}{self._weight_label(aktif)}")
        print(f"Mesaj       : {s['toplam_mesaj']} (modele giden: {s['pencerede']})")
        print(
            f"Bağlam      : ~{s['pencere_karakter']} karakter konuşma "
            f"+ {s['sistem_karakter']} karakter sistem"
        )
        if s["toplam_mesaj"] > s["pencerede"]:
            print(
                "Not         : pencere doldu, eski mesajlar modele gönderilmiyor. "
                "Kayıt yine de tam tutuluyor."
            )
        print()

    def _handle_model_command(self, arg: str) -> None:
        """
        Ayarların bugünkü karşılığı. Kurulu modeller motordan çekilir
        (elle liste tutulmaz); seçim ayarlar.yaml'a yazılır ve sonraki
        açılışlarda da geçerli olur. İleride bir ayarlar ekranı aynı iki
        kaynağı kullanacak.
        """
        client = self.pipeline.model_client
        try:
            kurulu = client.list_available()
        except Exception as exc:  # noqa: BLE001
            print("Gövde: model listesi alınamadı — %s\n" % exc)
            return

        if not arg:
            self._print_models(kurulu)
            return

        parcalar = arg.split(maxsplit=1)
        rol = parcalar[0].lower()
        if rol not in ("hafif", "agir", "ağır") or len(parcalar) < 2:
            print("Gövde: kullanım -> /model hafif <ad>   ya da   /model agir <ad>\n")
            return
        rol = "hafif" if rol == "hafif" else "agir"

        istenen = parcalar[1].strip()
        secim = self._resolve_model_name(istenen, kurulu)
        if secim is None:
            print(
                "Gövde: '%s' motorda kurulu değil. İndirmeniz gerekebilir. "
                "Liste için: /model\n" % istenen
            )
            return

        if self.config:
            alan = "hafif_model" if rol == "hafif" else "agir_model"
            setattr(self.config, alan, secim)
        try:
            self._ayarlar().model_yaz(rol, secim)
            print("Gövde: '%s' modeli artık '%s'. Kalıcı olarak kaydedildi.\n" % (rol, secim))
        except Exception as exc:  # noqa: BLE001
            print("Gövde: model '%s' oldu ama kaydedilemedi — %s\n" % (secim, exc))

    def _model_olc(self, arg: str = "") -> None:
        """
        Kurulu modelleri ölçer, rol önerir ve güncellemeyi SORAR.
        Hiçbir şey otomatik değiştirilmez, hiçbir model otomatik
        silinmez — ölçüm bir tavsiyedir, karar kullanıcınındır.
        """
        from .model_olcer import ModelOlcer, silme_komutlari, tablo

        client = self.pipeline.model_client
        hedefler = [m for m in arg.split() if m] or None
        try:
            kurulu = client.list_available()
        except Exception as exc:  # noqa: BLE001
            print("Gövde: model listesi alınamadı — %s\n" % exc)
            return
        if not kurulu:
            print("Gövde: motorda kurulu model yok.\n")
            return

        sayi = len(hedefler or kurulu)
        print()
        print("%d model ölçülecek. Her modelde üç sınav var:" % sayi)
        print("  sohbet (serbest metin) · karar (Dispatcher JSON) · kod (Node tasarımı)")
        print("Bu birkaç dakika sürebilir; modeller tek tek belleğe yüklenir.")
        if not self._onay_al("Başlayayım mı?"):
            print("Gövde: vazgeçildi.\n")
            return

        print()
        olcer = ModelOlcer(client, bildir=lambda m: print("  … %s" % m))
        rapor = olcer.olc(hedefler)

        print()
        print(tablo(rapor))
        print()
        print("Not: bu ölçüm HIZI ölçer, kaliteyi değil. 'Çalışan Node yazabiliyor")
        print("     mu' sorusunu agir_model_karsilastir.py cevaplar.")
        print()

        simdiki_hafif = getattr(self.config, "hafif_model", None)
        simdiki_agir = getattr(self.config, "agir_model", None)
        print("ÖNERİ")
        print("  hafif: %s  (şimdiki: %s)" % (rapor.hafif_oneri or "-", simdiki_hafif))
        print("  agir : %s  (şimdiki: %s)" % (rapor.agir_oneri or "-", simdiki_agir))
        print()

        self._model_guncelle_sor(rapor, simdiki_hafif, simdiki_agir)
        self._gereksizleri_goster(rapor)

    def _model_guncelle_sor(self, rapor, simdiki_hafif, simdiki_agir) -> None:
        degisecek = (
            rapor.hafif_oneri and rapor.hafif_oneri != simdiki_hafif
        ) or (rapor.agir_oneri and rapor.agir_oneri != simdiki_agir)
        if not degisecek:
            print("Seçili modeller zaten öneriyle aynı.\n")
            return

        print("Güncelleyeyim mi?  [hafif / agir / ikisi / hayır]")
        try:
            cevap = input("Seçim: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return

        if cevap in ("hayır", "hayir", "h", "", "yok"):
            print("Gövde: değişiklik yapılmadı.\n")
            return

        secilenler = []
        if cevap in ("hafif", "ikisi") and rapor.hafif_oneri:
            secilenler.append(("hafif", rapor.hafif_oneri))
        if cevap in ("agir", "ağır", "ikisi") and rapor.agir_oneri:
            secilenler.append(("agir", rapor.agir_oneri))
        if not secilenler:
            print("Gövde: anlaşılmadı, değişiklik yapılmadı.\n")
            return

        for rol, ad in secilenler:
            if self.config:
                setattr(
                    self.config, "hafif_model" if rol == "hafif" else "agir_model", ad
                )
            try:
                self._ayarlar().model_yaz(rol, ad)
                print("  %s → %s (kalıcı olarak kaydedildi)" % (rol, ad))
            except Exception as exc:  # noqa: BLE001
                print("  %s → %s (kaydedilemedi: %s)" % (rol, ad, exc))
        print()

    @staticmethod
    def _gereksizleri_goster(rapor) -> None:
        from .model_olcer import silme_komutlari

        komutlar = silme_komutlari(rapor)
        if not komutlar:
            print("Gereksiz görünen model yok.\n")
            return
        print("YER AÇMAK İSTERSENİZ")
        print("Aşağıdakiler ölçümde öne çıkmadı. Gövde HİÇBİR ŞEY SİLMEZ;")
        print("komutları siz çalıştırırsınız:")
        print()
        print(komutlar)
        print()

    def _print_models(self, kurulu: list) -> None:
        hafif = self.config.hafif_model if self.config else None
        agir = self.config.agir_model if self.config else None
        print("Motorda kurulu modeller:")
        for ad in kurulu:
            print("   %s%s" % (ad, self._weight_label(ad)))
        print()
        print("  hafif (sohbet) : %s" % (hafif or "(seçilmedi)"))
        print("  agir  (derin)  : %s" % (agir or "(seçilmedi)"))
        print()
        print("Değiştirmek için: /model hafif <ad>  |  /model agir <ad>")
        print("Seçim kalıcıdır (ayarlar.yaml).\n")

    def _ayarlar(self) -> Ayarlar:
        return Ayarlar(self.config.ayarlar_path)

    def _handle_node_command(self, arg: str = "") -> None:
        if arg:
            parcalar = arg.split(maxsplit=1)
            alt = parcalar[0].lower()
            kalan = parcalar[1].strip() if len(parcalar) > 1 else ""
            if alt == "yaz":
                self._node_taslak_yaz(kalan)
                return
            if alt == "taslak":
                self._node_taslaklari_goster()
                return
            if alt == "onayla":
                self._node_onayla(kalan)
                return
            if alt == "sil":
                self._node_taslak_sil(kalan)
                return
            if alt in ("yukle", "yükle", "kur"):
                self._node_yukle(kalan)
                return
            if alt == "paketle":
                self._node_paketle(kalan)
                return
            if alt in ("kaldir", "kaldır"):
                self._node_kaldir(kalan)
                return
            if alt in ("kurulu", "kurulular"):
                self._node_kurulular()
                return
            print("Gövde: kullanım -> /node | /node yaz <istek> | /node yukle <ad|zip>")
            print("       /node paketle <ad> | /node kaldir <ad> | /node kurulu")
            print("       /node taslak | /node onayla <ad> | /node sil <ad>\n")
            return

        defter = self.node_defteri
        if defter is None:
            print("Gövde: Node defteri yok.\n")
            return

        if not defter.nodelar:
            print("Kayıtlı Node yok. (nodes/ klasörüne dosya ekleyin.)")
        else:
            print("Kayıtlı Node'lar:")
            for node in defter.nodelar:
                etiket = ""
                if getattr(node, "mcp", False):
                    etiket = "  [MCP: %s]" % getattr(node, "mcp_sunucu", "?")
                    if getattr(node, "yazma_yetkili", False):
                        etiket += " [YAZMA%s]" % (
                            "" if getattr(node, "izin_verildi", False) else " - İZİN YOK"
                        )
                # `menu` metin YA DA liste olabilir (çoklu menü); .strip()
                # doğrudan çağrılınca listede çöküyordu.
                menuler = menuleri_coz(getattr(node, "menu", ""))
                etiket += (
                    "  ·  menü: %s" % ", ".join(menuler) if menuler else "  ·  menüsüz"
                )
                print("  %s [%s]%s" % (node.ad, node.agirlik, etiket))
                print("      %s" % node.tetik_ifadesi)
                if node.parametreler:
                    print("      parametreler: %s" % ", ".join(node.parametreler))

        for ad, uyari in defter.uyarilar:
            print("  ! %s: %s" % (ad, uyari))

        cakismalar = getattr(defter, "cakismalar", [])
        if cakismalar:
            print()
            print("Çakışmalar:")
            for c in cakismalar:
                print("  ! %s" % c)

        if defter.redler:
            print()
            print("Reddedilenler:")
            for red in defter.redler:
                print("  %s (%s): %s" % (red.ad, red.kaynak, red.sebep))

        taslak = self.node_yazar.taslaklar() if self.node_yazar else []
        if taslak:
            print()
            print("Onay bekleyen taslak: %d ('/node taslak' ile bakın)" % len(taslak))
        print()

    def _node_taslak_yaz(self, istek: str) -> None:
        """
        Üretim hattını terminalden sürer. Hat soru sormaz, "şu cevapları
        istiyorum" der; toplamak bu katmanın işidir (tarayıcı arayüzü de
        aynı hattı başka türlü sürebilsin diye).
        """
        if not istek:
            print("Gövde: kullanım -> /node yaz <ne yapacak>\n")
            return
        if self.uretim_hatti is None:
            print("Gövde: üretim hattı yok.\n")
            return
        if not (self.config and self.config.agir_model):
            print("Gövde: Node yazımı ağır model ister. '/model agir <ad>' ile seçin.")
            print("       Node tasarlamak bir mimari karardır, sohbet modeli yetmez.\n")
            return

        from .node_uretim import BITTI, IPTAL, ONAY, SORULAR

        print("  … ağır model isteği çözümlüyor (%s)..." % self.config.agir_model)
        durum = self.uretim_hatti.basla(istek)
        if durum.asama == IPTAL:
            print("Gövde: %s\n" % durum.mesaj)
            return

        self._isleri_goster(durum)

        cevaplar = self._sorulari_sor(durum.sorular)
        if cevaplar is None:
            print("Gövde: vazgeçildi.\n")
            return

        self._hazir_cozum_ara(hat)

        durum = self.uretim_hatti.cevapla(cevaplar)
        if durum.asama == IPTAL:
            print("\nGövde: %s\n" % durum.mesaj)
            return

        print("\n%s" % durum.mesaj)
        print("Maliyet: %s" % durum.maliyet)
        if not self._onay_al("Yazayım mı?"):
            print("Gövde: vazgeçildi.\n")
            return

        print()
        durum = self.uretim_hatti.onayla()
        self._uretim_sonuclarini_goster(durum)

    def _isleri_goster(self, durum) -> None:
        if durum.gecmis_kaniti:
            print("\n  not: %s" % durum.gecmis_kaniti)
        print()
        if len(durum.isler) == 1:
            print("Bu istek tek bir iş.")
        else:
            print("Bu istek %d ayrı iş içeriyor:" % len(durum.isler))
        for sira, is_ in enumerate(durum.isler, start=1):
            if is_.durum == "var":
                etiket = "VAR: %s" % is_.mevcut
            elif is_.durum == "yetersiz":
                etiket = "YETERSİZ: %s" % is_.mevcut
            else:
                etiket = "YENİ"
            print("  %d. %-18s %-20s %s" % (sira, is_.ad, etiket, is_.aciklama))

    def _sorulari_sor(self, sorular):
        """Bütün sorular tek pakette sorulur (denetim bulgusu S-03)."""
        if not sorular:
            return {}
        cevaplar = {}
        print()
        for soru in sorular:
            print(soru.metin)
            if soru.aciklama:
                for satir in _sar(soru.aciklama, 68):
                    print("   %s" % satir)
            ipucu = ("[%s]" % "/".join(soru.secenekler)) if soru.secenekler else ""
            if not soru.zorunlu:
                ipucu += " (boş bırakılabilir)"
            try:
                cevap = input("  %s: " % ipucu.strip()).strip()
            except (EOFError, KeyboardInterrupt):
                print()
                return None
            if soru.zorunlu and not cevap and soru.secenekler:
                cevap = soru.secenekler[0]
            cevaplar[soru.anahtar] = cevap
        return cevaplar

    def _uretim_sonuclarini_goster(self, durum) -> None:
        basarili = 0
        for sonuc in durum.sonuclar:
            isaret = "+" if sonuc.basarili else "-"
            print("%s %s — %s (%d deneme)"
                  % (isaret, sonuc.ad, sonuc.mesaj, sonuc.deneme_sayisi))
            if sonuc.deneme_raporu:
                print(sonuc.deneme_raporu.ozet())
            for sorun in sonuc.sorunlar[:4]:
                print("    sorun: %s" % sorun)
            if sonuc.yol:
                print("    dosya: %s" % sonuc.yol)
            basarili += 1 if sonuc.basarili else 0
            print()

        if basarili:
            print("Bir sonraki açılışta devreye girecek.")
            # S-08: Node yazmak geri dönüşü olan bir karar olmalı.
            print("Beğenmezseniz: /node kaldir <ad>  ·  dosyayı silmek de yeter.\n")
        else:
            print("Hiçbir Node üretilemedi. Son denemeler incelenmek üzere")
            print("diskte bırakıldı; isterseniz elle düzeltebilirsiniz.\n")

    def _tur_sor(self, rapor) -> None:
        """
        plugin mi mod mu — yalnızca BELİRSİZSE sorulur.

        Belirsizlik ölçütü: Node hiç parametre almıyorsa, girdisi ancak
        bir önceki adımdan gelebilir. Böyle bir Node zinciri başlatamaz;
        yani muhtemelen bir moddur. Parametresi olan Node tek başına
        çağrılabilir, sorulmasına gerek yok.
        """
        if rapor.yol is None or not rapor.yol.is_file():
            return
        kod = rapor.yol.read_text(encoding="utf-8")
        if "parametreler = {}" not in kod.replace(" ", "").replace(
            "parametreler={}", "parametreler = {}"
        ):
            return
        if "tur = " in kod or "tur=" in kod:
            return

        print("\n  '%s' hiç parametre almıyor — girdisi ancak bir önceki" % rapor.ad)
        print("  adımdan gelebilir. Tek başına çalışabilir mi?")
        print("    e = evet, tek başına da çağrılabilir (plugin)")
        print("    h = hayır, hep bir zincirin ortasında olur (mod)")
        try:
            cevap = input("  [e/h]: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if cevap not in ("h", "hayır", "hayir", "m", "mod"):
            return

        yeni = self._tur_satiri_ekle(kod, "mod")
        rapor.yol.write_text(yeni, encoding="utf-8")
        print("  '%s' mod olarak işaretlendi. Zinciri başlatamaz.\n" % rapor.ad)

    @staticmethod
    def _tur_satiri_ekle(kod: str, tur: str) -> str:
        satirlar = kod.splitlines()
        for i, satir in enumerate(satirlar):
            if satir.strip().startswith("parametreler"):
                girinti = satir[: len(satir) - len(satir.lstrip())]
                satirlar.insert(i + 1, '%stur = "%s"' % (girinti, tur))
                return "\n".join(satirlar) + "\n"
        return kod

    @staticmethod
    def _onay_al(soru: str) -> bool:
        try:
            cevap = input("%s [e/h]: " % soru).strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return False
        return cevap in ("", "e", "evet", "y", "yes")

    def _node_yukle(self, hedef: str) -> None:
        """Blender'daki 'install addon' karşılığı: paketi/dosyayı yerine koyar."""
        pk = self.node_paketleyici
        if pk is None:
            print("Gövde: Node paketleyici yok.\n")
            return
        if not hedef:
            gelenler = pk.gelenler()
            if not gelenler:
                print("Gelen kutusu boş. nodes/ altına bir .py ya da .zip koyun.\n")
                return
            print("Gelen kutusunda kurulmayı bekleyenler:")
            for yol in gelenler:
                print("  %s" % yol.name)
            print("\nKurmak için: /node yukle <ad>  ya da  /node yukle <zip yolu>\n")
            return

        guncelle = False
        parcalar = hedef.split()
        if len(parcalar) > 1 and parcalar[-1].lower() in ("guncelle", "güncelle"):
            guncelle = True
            hedef = " ".join(parcalar[:-1])

        try:
            sonuc = pk.yukle(hedef, guncelle=guncelle)
        except Exception as exc:  # noqa: BLE001
            print("Gövde: kurulamadı — %s\n" % exc)
            return

        print("Kuruldu: %s" % sonuc.hedef)
        if sonuc.kunye:
            print("  sürüm   : %s" % sonuc.kunye.surum)
            if sonuc.kunye.agirlik:
                print("  ağırlık : %s" % sonuc.kunye.agirlik)
            if sonuc.kunye.aciklama:
                print("  açıklama: %s" % sonuc.kunye.aciklama)
        if sonuc.rapor and sonuc.rapor.dikkat:
            print("  Dikkat edilecekler (engel değil, siz bakın):")
            for not_ in sonuc.rapor.dikkat:
                print("    - %s" % not_)
        for not_ in sonuc.notlar:
            print("  not: %s" % not_)
        print("Bir sonraki açılışta devreye girecek.\n")

    def _node_paketle(self, ad: str) -> None:
        pk = self.node_paketleyici
        if pk is None or not ad:
            print("Gövde: kullanım -> /node paketle <ad>\n")
            return
        try:
            zip_yolu = pk.paketle(ad)
        except Exception as exc:  # noqa: BLE001
            print("Gövde: paketlenemedi — %s\n" % exc)
            return
        print("Paketlendi: %s" % zip_yolu)
        print("İçinde: Node kodu, künye (node.yaml) ve yazıldığı kurallar.\n")

    def _node_kaldir(self, ad: str) -> None:
        pk = self.node_paketleyici
        if pk is None or not ad:
            print("Gövde: kullanım -> /node kaldir <ad>\n")
            return
        if pk.kaldir(ad):
            print("Kaldırıldı: %s (silinmedi, gelen kutusuna alındı)\n" % ad)
        else:
            print("Gövde: '%s' kurulu değil.\n" % ad)

    def _node_kurulular(self) -> None:
        pk = self.node_paketleyici
        if pk is None:
            print("Gövde: Node paketleyici yok.\n")
            return
        kunyeler = pk.kurulular()
        if not kunyeler:
            print("Kurulu Node yok.\n")
        else:
            print("Kurulu Node'lar:")
            for k in kunyeler:
                satir = "  %s  v%s" % (k.ad, k.surum)
                if k.agirlik:
                    satir += "  [%s]" % k.agirlik
                print(satir)
                if k.aciklama:
                    print("      %s" % k.aciklama)
        gelenler = pk.gelenler()
        if gelenler:
            print("\nGelen kutusunda bekleyen: %d ('/node yukle' ile kurun)"
                  % len(gelenler))
        print()

    def _node_taslaklari_goster(self) -> None:
        if self.node_yazar is None:
            print("Gövde: Node yazar yok.\n")
            return
        raporlar = self.node_yazar.taslaklar()
        if not raporlar:
            print("Onay bekleyen taslak yok.\n")
            return
        print("Taslaklar (hiçbiri çalıştırılmıyor):")
        for rapor in raporlar:
            print("\n  %s  (%s)" % (rapor.ad, rapor.yol))
            self._taslak_raporu(rapor, girinti="    ")
        print()

    @staticmethod
    def _taslak_raporu(rapor, girinti: str = "  ") -> None:
        print("%sDenetim: %s" % (girinti, "geçti" if rapor.gecerli else "GEÇMEDİ"))
        for sorun in rapor.sorunlar:
            print("%s  - %s" % (girinti, sorun))
        if rapor.dikkat:
            print("%sDikkat edilecekler (engel değil, siz bakın):" % girinti)
            for not_ in rapor.dikkat:
                print("%s  - %s" % (girinti, not_))

    def _node_onayla(self, ad: str) -> None:
        if not ad:
            print("Gövde: kullanım -> /node onayla <ad>\n")
            return
        if self.node_yazar is None:
            print("Gövde: Node yazar yok.\n")
            return
        try:
            hedef = self.node_yazar.onayla(ad)
        except Exception as exc:  # noqa: BLE001
            print("Gövde: onaylanamadı — %s\n" % exc)
            return
        print("Onaylandı: %s" % hedef)
        print("Bir sonraki açılışta devreye girecek.\n")

    def _node_taslak_sil(self, ad: str) -> None:
        if not ad or self.node_yazar is None:
            print("Gövde: kullanım -> /node sil <ad>\n")
            return
        if self.node_yazar.sil(ad):
            print("Taslak silindi: %s\n" % ad)
        else:
            print("Gövde: '%s' taslağı yok.\n" % ad)

    def _handle_mcp_command(self, arg: str) -> None:
        kopru = self.mcp_koprusu
        if arg:
            parcalar = arg.split(maxsplit=1)
            if parcalar[0].lower() not in ("izin", "yasak") or len(parcalar) < 2:
                print("Gövde: kullanım -> /mcp izin <arac>  |  /mcp yasak <arac>\n")
                return
            ad = parcalar[1].strip()
            izinli = parcalar[0].lower() == "izin"
            node = self.node_defteri.bul(ad) if self.node_defteri else None
            if node is None or not getattr(node, "mcp", False):
                print("Gövde: '%s' diye bir MCP aracı yok. /mcp ile bakın.\n" % ad)
                return
            node.izin_verildi = izinli
            if self.config is not None:
                self.config.mcp_izinler[ad] = izinli
            try:
                ayarlar = self._ayarlar()
                veri = ayarlar.oku()
                veri.setdefault("mcp", {}).setdefault("izinler", {})[ad] = izinli
                ayarlar.yaz(veri)
                print("Gövde: '%s' %s. Kalıcı olarak kaydedildi.\n"
                      % (ad, "izinli" if izinli else "yasaklı"))
            except Exception as exc:  # noqa: BLE001
                print("Gövde: ayarlandı ama kaydedilemedi — %s\n" % exc)
            return

        tanimlar = self.config.mcp_sunucular if self.config else {}
        if not tanimlar:
            print("Tanımlı MCP sunucusu yok.")
            print("config.yaml -> mcp.sunucular altına ekleyebilirsiniz.")
            print("Hazır sunucular: dosya sistemi, git/GitHub, Postgres, tarayıcı...\n")
            return

        print("MCP sunucuları:")
        for ad, tanim in tanimlar.items():
            durum = "açık" if (tanim or {}).get("acik") else "kapalı"
            bagli = "bağlı" if kopru and ad in kopru.sunucular else "-"
            print("  %s: %s (%s)" % (ad, durum, bagli))
        if kopru and kopru.hatalar:
            print("\nBağlanamayanlar:")
            for ad, sebep in kopru.hatalar:
                print("  %s: %s" % (ad, sebep))

        mcp_nodelar = [
            n for n in (self.node_defteri.nodelar if self.node_defteri else [])
            if getattr(n, "mcp", False)
        ]
        if mcp_nodelar:
            print("\nİthal araçlar:")
            for n in mcp_nodelar:
                if getattr(n, "yazma_yetkili", False):
                    isaret = "izinli" if getattr(n, "izin_verildi", False) else "İZİN YOK"
                    print("  %s  [yazma - %s]" % (n.ad, isaret))
                else:
                    print("  %s  [okuma]" % n.ad)
            print("\nYazma araçları varsayılan kilitlidir: /mcp izin <arac>")
        print()

    def _handle_kod_command(self, arg: str) -> None:
        from pathlib import Path as _Path

        if not self.config:
            print("Gövde: yapılandırma yok.\n")
            return

        if arg:
            parcalar = arg.split(maxsplit=1)
            anahtar = parcalar[0].lower()
            deger = parcalar[1].strip() if len(parcalar) > 1 else ""

            if anahtar in ("dizin", "cikti", "çıktı") and deger:
                yol = _Path(deger).expanduser()
                if anahtar == "dizin" and not yol.is_dir():
                    print("Gövde: '%s' bir dizin değil.\n" % yol)
                    return
                if anahtar != "dizin":
                    try:
                        yol.mkdir(parents=True, exist_ok=True)
                    except OSError as exc:
                        print("Gövde: çıktı dizini oluşturulamadı — %s\n" % exc)
                        return
                alan_adi = "dizin" if anahtar == "dizin" else "cikti_dizini"
                if anahtar == "dizin":
                    self.config.kod_dizini = yol.resolve()
                else:
                    self.config.cikti_dizini = yol.resolve()
                self._kod_alanini_yenile()
                self._kod_ayari_yaz(alan_adi, str(yol.resolve()))
                return

            if anahtar == "kip" and deger.lower() in ("cikti", "çıktı", "yerinde"):
                kip = "yerinde" if deger.lower() == "yerinde" else "cikti"
                self.config.kod_kip = kip
                self._kod_alanini_yenile()
                self._kod_ayari_yaz("kip", kip)
                if kip == "yerinde":
                    print(
                        "        Dikkat: bu kipte dosyalar yerinde değişir ve "
                        "git zorunludur.\n"
                    )
                return

            print("Gövde: kullanım -> /kod dizin <yol> | /kod cikti <yol> | "
                  "/kod kip cikti|yerinde\n")
            return

        self._kod_durumu()

    def _kod_ayari_yaz(self, alan: str, deger: str) -> None:
        try:
            ayarlar = self._ayarlar()
            veri = ayarlar.oku()
            veri.setdefault("kod", {})[alan] = deger
            ayarlar.yaz(veri)
            print("Gövde: kod.%s = %s. Kalıcı olarak kaydedildi.\n" % (alan, deger))
        except Exception as exc:  # noqa: BLE001
            print("Gövde: ayarlandı ama kaydedilemedi — %s\n" % exc)

    def _kod_alanini_yenile(self) -> None:
        if self.kod_hizmeti is None or not self.config.kod_dizini:
            return
        from .kod_alani import KodAlani

        self.kod_hizmeti.alan = KodAlani(
            kok=self.config.kod_dizini,
            kip=self.config.kod_kip,
            cikti_kok=self.config.cikti_dizini,
            git_zorunlu=self.config.git_zorunlu,
            azami_dosya_boyutu=self.config.azami_dosya_boyutu,
        )

    def _kod_durumu(self) -> None:
        cfg = self.config
        print("Kip          : %s" % cfg.kod_kip)
        print("Kaynak dizin : %s" % (cfg.kod_dizini or "(ayarlanmadı)"))
        if cfg.kod_kip == "cikti":
            print("Çıktı dizini : %s" % (cfg.cikti_dizini or "(ayarlanmadı)"))
        print("Uygulayıcı   : %s" % cfg.kodlayici)
        print("Ağır model   : %s" % (cfg.agir_model or "(seçilmedi)"))

        eksik = []
        if not cfg.kod_dizini:
            eksik.append("/kod dizin <yol>")
        if cfg.kod_kip == "cikti" and not cfg.cikti_dizini:
            eksik.append("/kod cikti <yol>")
        if not cfg.agir_model:
            eksik.append("/model agir <ad>")

        if cfg.kod_kip == "cikti":
            print("Durum        : %s" % ("hazır" if not eksik else "eksik ayar var"))
            print("               Orijinal dosyalara dokunulmaz; sonuç çıktı")
            print("               dizininde zaman damgalı klasöre yazılır.")
        else:
            alan = self.kod_hizmeti.alan if self.kod_hizmeti else None
            if alan is None:
                print("Durum        : kaynak dizin ayarlanmadı")
            elif not alan.git_deposu_mu():
                print("Durum        : git deposu DEĞİL — yerinde kip reddedilecek")
            elif alan.kirli_mi():
                print("Durum        : commit'lenmemiş değişiklik var")
            else:
                print("Durum        : hazır")

        for komut in eksik:
            print("Eksik        : %s" % komut)
        if not cfg.agir_model:
            print(
                "\nNot: kod yazma ağır model ister. Sohbet modeli (llama3 gibi) "
                "kod düzenlemede yetersiz kalır."
            )
            print("     Öneri: qwen3-coder-next ya da qwen2.5-coder")
        print()

    def _handle_tetik_command(self) -> None:
        defter = self.tetik_defteri
        if defter is None or not defter.tetikler:
            print("Tanımlı tetikleyici yok.")
            print("tetikleyiciler.yaml dosyasına kural ekleyebilirsiniz.\n")
            return

        print("Tetikleyiciler (bunlar model kararı olmadan doğrudan çalışır):")
        for t in defter.tetikler:
            satir = "  \"%s\" -> %s" % (t.de, t.calistir)
            if t.parametreler:
                satir += "  (%s)" % ", ".join(t.parametreler)
            print(satir)
        for ad, sebep in defter.redler:
            print("  ! %s: %s" % (ad, sebep))
        print()

    def _organ_eksigi(self, ad: str) -> str:
        """
        Organ gerçekten başlayabilir mi? Bağımlılıkları çalışma anında
        kontrol edilir; eksikse NE eksik olduğu söylenir — 'açıldı' deyip
        sessizce çalışmamak kullanıcıyı yanıltır.

        Önce `ORGAN_KAYIT`e (gövdeyle gelen), yoksa `parca_defteri`ye
        (organlar/ klasöründen taranan) bakar — bootstrap.py'nin organ
        bağlama sırasıyla aynı iki kaynak.
        """
        organ = organ_olustur(ad) or defterden_organ(ad, self.parca_defteri)
        if organ is None:
            return "organ kurulamadı"
        deneme = getattr(organ, "bagimliliklari_dene", None)
        if callable(deneme):
            try:
                deneme()
            except Exception as exc:  # noqa: BLE001
                return str(exc)
        return ""

    def _organ_durumu(self, ad: str) -> str:
        eksik = self._organ_eksigi(ad)
        return "  (%s)" % eksik if eksik else ""

    def _handle_arayuz(self) -> None:
        """
        Tarayıcı arayüzünü açar. Terminal çalışmaya devam eder —
        arayüz ikinci bir ön yüzdür, yerine geçen değil.
        """
        if self._arayuz is not None:
            print("Arayüz zaten açık: %s\n" % self._arayuz.adres)
            return
        try:
            from .arayuz import Arayuz
        except Exception as exc:  # noqa: BLE001
            print("Gövde: arayüz yüklenemedi — %s\n" % exc)
            return
        try:
            self._arayuz = Arayuz(
                pipeline=self.pipeline,
                node_defteri=self.node_defteri,
                persistent_memory=self.persistent_memory,
                config=self.config,
                node_paketleyici=self.node_paketleyici,
                yurutucu=getattr(self, 'node_yurutucu', None),
                olay_akisi=getattr(self, 'olay_akisi', None),
                parca_defteri=getattr(self, 'parca_defteri', None),
                uretim_hatti=self.uretim_hatti,
                komut_koprusu=self.komut_calistir_ve_yakala,
            )
            adres = self._arayuz.baslat()
            self._arayuz.tarayicida_ac()
        except Exception as exc:  # noqa: BLE001
            self._arayuz = None
            print("Gövde: arayüz açılamadı — %s\n" % exc)
            return
        print("Arayüz açık: %s" % adres)
        print("Adresteki jeton olmadan sayfa açılmaz; sunucu yalnızca")
        print("bu makineden erişilebilir. Terminal çalışmaya devam ediyor.\n")

    def _plugin_arayuz_koprusu(self):
        """
        `Arayuz.plugin_calistir()`'i (menüdekiyle birebir aynı yol,
        B-01 korumalı Node çağrıları dahil) terminalden de kullanmak
        için — sunucuyu BAŞLATMADAN yalnızca nesneyi kurar. `/arayuz`
        zaten açıksa onu tekrar kullanır, tekrar kurmaz.
        """
        if self._arayuz is not None:
            return self._arayuz
        from .arayuz import Arayuz

        return Arayuz(
            pipeline=self.pipeline,
            node_defteri=self.node_defteri,
            persistent_memory=self.persistent_memory,
            config=self.config,
            node_paketleyici=self.node_paketleyici,
            yurutucu=getattr(self, "node_yurutucu", None),
            olay_akisi=getattr(self, "olay_akisi", None),
            parca_defteri=getattr(self, "parca_defteri", None),
            uretim_hatti=self.uretim_hatti,
        )

    def _handle_plugin_command(self, arg: str) -> None:
        """
        Plugin'ler iki yoldan zaten çalışabiliyor: menüden elle
        (Bölüm 58) ve sohbetten doğal dille (`tetik_ifadesi` doluysa,
        Dispatcher). Ama `tetik_ifadesi` boş bırakılmış (yalnızca
        menüden çalışsın diye tasarlanmış) bir plugin, yalnızca
        tarayıcı arayüzü olmayan bir terminal oturumunda hiç
        ulaşılamaz kalıyordu. Bu komut o boşluğu kapatıyor.
        """
        if self.parca_defteri is None or not self.parca_defteri.pluginler:
            print("Gövde: kurulu plugin yok.\n")
            return

        if not arg:
            print("Kurulu plugin'ler:")
            for ad, kayit in sorted(self.parca_defteri.pluginler.items()):
                p = kayit.plugin
                durum = "" if kayit.calisabilir else (
                    "  (eksik: %s)" % ", ".join(kayit.eksik_nodelar)
                )
                print("  %s — %s%s" % (ad, p.baslik or ad, durum))
            print()
            print("Çalıştırmak için: /plugin <ad> [metin ya da anahtar=değer ...]\n")
            return

        parcalar = arg.split(maxsplit=1)
        ad = parcalar[0]
        kalan = parcalar[1] if len(parcalar) > 1 else ""

        if self.parca_defteri.plugin_bul(ad) is None:
            print("Gövde: '%s' diye bir plugin yok. Liste için: /plugin\n" % ad)
            return

        # "anahtar=değer anahtar2=değer2" ise parametre sözlüğü;
        # değilse serbest metin (girdi.metin / girdi.parametre(ad, girdi.metin)
        # örüntüsünü kullanan plugin'ler için — bkz. PLUGIN_YAZMA.md 7.5).
        parcalar_kv = kalan.split()
        if kalan and all("=" in p for p in parcalar_kv):
            parametreler = dict(p.split("=", 1) for p in parcalar_kv)
        else:
            parametreler = {"_metin": kalan}

        arayuz = self._plugin_arayuz_koprusu()
        sonuc = arayuz.plugin_calistir(ad, parametreler)
        if "hata" in sonuc:
            print("Gövde: %s\n" % sonuc["hata"])
        else:
            print(sonuc.get("cikti", ""))
            print()

    def _handle_kabul_command(self) -> None:
        """
        `kabul/` klasörünü hemen tarar — türü belirtilmemiş, dışarıda
        yazılmış Node/Plugin/Organ dosyalarını AST üzerinden (koda hiç
        dokunmadan) tanır, geçerliyse doğru klasöre taşır. Bölüm 65.
        """
        from pathlib import Path as _Path

        from .kabul import tara_ve_yerlestir

        proje_kok = _Path(__file__).resolve().parent.parent
        kabul_dizini = proje_kok / "kabul"

        bekleyenler = (
            [p for p in kabul_dizini.glob("*.py") if not p.name.startswith("_")]
            if kabul_dizini.is_dir()
            else []
        )
        if not bekleyenler:
            print("Gövde: kabul/ boş, taranacak dosya yok.\n")
            return

        sonuclar = tara_ve_yerlestir(kabul_dizini, proje_kok)
        for sonuc in sonuclar:
            if sonuc.tasindi_mi:
                print(f"  ✓ '{sonuc.dosya}' → {sonuc.tur} olarak tanındı, kuruldu.")
            else:
                print(f"  ✗ '{sonuc.dosya}' reddedildi — {'; '.join(sonuc.sorunlar)}")
        kurulan = sum(1 for s in sonuclar if s.tasindi_mi)
        if kurulan:
            print(f"\nGövde: {kurulan} dosya kuruldu. Bir sonraki açılışta devreye girer.\n")
        else:
            print()

    def _tum_organ_adlari(self) -> list:
        """
        Gövdeyle gelen (`ORGAN_KAYIT`, örn. mikrofon) + `organlar/`
        klasöründen taranan (dışarıda yazılmış) organların BİRLEŞİMİ.
        Bölüm 59'da bulunan, üç kez ertelenen boşluk burada kapanıyor:
        `/organ` artık yalnızca sabit listeye bakmıyor.
        """
        adlar = list(ORGAN_KAYIT)
        if self.parca_defteri is not None:
            for ad in self.parca_defteri.organlar:
                if ad not in adlar:
                    adlar.append(ad)
        return adlar

    def _handle_organ_command(self, arg: str) -> None:
        """
        Organlar varsayılan olarak KAPALIDIR (Bölüm 17.3). Bir organ
        tasarlanmış ama henüz kurulmamış olabilir; ayarı yine de açılır,
        organ eklendiği gün kendiliğinden devreye girer.
        """
        tum_organlar = self._tum_organ_adlari()
        if not arg:
            print("Girdi organları (sürekli dinleyenler):")
            for ad in tum_organlar:
                acik = self.config.organ_acik(ad) if self.config else False
                ek = self._organ_durumu(ad)
                print("  %s: %s%s" % (ad, "açık" if acik else "kapalı", ek))
            print()
            print("Değiştirmek için: /organ <ad> ac   |   /organ <ad> kapa\n")
            return

        parcalar = arg.split()
        if len(parcalar) < 2 or parcalar[1].lower() not in ("ac", "aç", "kapa"):
            print("Gövde: kullanım -> /organ <ad> ac   |   /organ <ad> kapa\n")
            return

        ad = parcalar[0]
        if ad not in tum_organlar:
            print("Gövde: '%s' diye bir organ yok. Liste için: /organ\n" % ad)
            return

        acik = parcalar[1].lower() in ("ac", "aç")
        if self.config:
            self.config.organlar[ad] = acik
        try:
            self._ayarlar().organ_yaz(ad, acik)
        except Exception as exc:  # noqa: BLE001
            print("Gövde: ayar kaydedilemedi — %s\n" % exc)
            return

        eksik = self._organ_eksigi(ad) if acik else ""
        if eksik:
            print(
                "Gövde: '%s' açık olarak kaydedildi ama şu an çalışamaz:\n"
                "        %s\n" % (ad, eksik)
            )
        else:
            print(
                "Gövde: '%s' %s. Bir sonraki açılışta geçerli olur.\n"
                % (ad, "açıldı" if acik else "kapatıldı")
            )

    def _weight_label(self, ad: str) -> str:
        agirlik = self.config.weight_of(ad) if self.config else None
        return f"  [{agirlik}]" if agirlik else ""

    @staticmethod
    def _resolve_model_name(arg: str, kurulu: list) -> str | None:
        """'llama3' yazınca 'llama3:latest' de kabul edilsin."""
        if arg in kurulu:
            return arg
        for ad in kurulu:
            if ad.split(":", 1)[0] == arg:
                return ad
        return None

    def _ask_model(self, user_input: str) -> None:
        printed = False

        def on_token(piece: str) -> None:
            nonlocal printed
            if not printed:
                sys.stdout.write("Gövde: ")
                printed = True
            sys.stdout.write(piece)
            sys.stdout.flush()

        try:
            reply = self.pipeline.handle(user_input, on_token=on_token)
        except Cancelled as cancelled:
            # Cevap beklenirken Ctrl+C: yalnızca bu istek iptal edilir,
            # oturum kapanmaz, konuşma geçmişi tutarlı kalır.
            if cancelled.partial:
                print("\n\n[iptal edildi — yarım cevap geçmişte tutuldu]\n")
            else:
                print("\nGövde: (iptal edildi)\n")
            return
        except Exception as exc:  # noqa: BLE001
            self._consecutive_errors += 1
            logger.error("Model isteği başarısız: %s", exc)
            self._gunluge("hata", "model isteği başarısız: %s" % exc)
            print(f"\nGövde: (hata) modele ulaşılamadı — {exc}")
            if self._consecutive_errors >= 2:
                print(
                    "        Üst üste hata alınıyor. Ollama hâlâ çalışıyor mu? "
                    "Başka bir terminalde 'ollama serve' deneyin.\n"
                    "        Konuşma kaybolmadı; /exit ile çıkarsanız kaydedilir."
                )
            print()
            return

        self._consecutive_errors = 0
        if printed:
            print("\n")
        else:
            print(f"Gövde: {reply}\n")

    # ------------------------------------------------------------------ #
    # Kapanış
    # ------------------------------------------------------------------ #

    def _shutdown(self) -> None:
        if self.session_memory.is_empty():
            print("Gövde kapanıyor. (Kaydedilecek bir konuşma yoktu.)")
            return

        project = self.active_project or self._resolve_project_on_exit()
        if project is None:
            print("Gövde kapanıyor. (Bu oturum kaydedilmedi.)")
            return

        summary = self._build_summary(project)

        try:
            self.persistent_memory.save_session(
                project=project,
                description=self._describe_session(),
                summary=summary,
            )
            print(f"Gövde kapanıyor. Oturum '{project}' altına kaydedildi.")
        except Exception as exc:  # noqa: BLE001
            logger.error("Oturum kaydedilemedi: %s", exc)
            print(f"Gövde kapanıyor. (Kayıt sırasında hata: {exc})")

    def _resolve_project_on_exit(self) -> str | None:
        """
        Aktif proje seçilmemişse kapanışta sorulur. Sormak, Bölüm 8.5'in
        izin verdiği en basit çözümdür (akıllı eşleştirme yok).

        Bunun tek alternatifi olan ortak bir 'isimsiz_proje' klasörü,
        Bölüm 8'in "hafıza tek bir yığın haline gelmemeli" ilkesini
        doğrudan ihlal ediyordu: alakasız oturumlar aynı guncel_durum.md
        içinde birikiyor ve hepsi bir sonraki açılışta modele gidiyordu.
        """
        print("\nBu oturum hangi projeye kaydedilsin?")
        print("(yeni bir isim yazabilir, /atla ile kaydetmeden çıkabilirsiniz)")
        for name in self.persistent_memory.read_index():
            print(f"  - {name}")

        try:
            answer = input("Proje adı: ").strip()
        except (EOFError, KeyboardInterrupt):
            answer = ""

        if answer.lower() in SKIP_TOKENS:
            return None

        if answer and is_valid_project_name(answer):
            return answer

        if answer:
            print("Gövde: geçersiz proje adı, tarihli bir kayda düşülüyor.")

        # Sorulamadı (boru hattı, EOF) ya da geçersiz cevap: ortak bir çöp
        # kutusuna değil, çakışmayan tarihli bir kayda yazılır.
        return f"kayit_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    def _describe_session(self) -> str:
        """index.md satırı için kısa açıklama: ilk kullanıcı mesajı."""
        first = self.session_memory.first_user_message()
        if not first:
            return "(açıklama yok)"
        first = " ".join(first.split())
        return first[:70] + ("..." if len(first) > 70 else "")

    def _build_summary(self, project: str) -> str:
        """
        Minimal özet: konuşmanın ham dökümü. İleride bu, modele
        "bu konuşmayı özetle" diye sorularak akıllandırılabilir —
        ama Bölüm 8.5 gereği bu aşamada yok, kasıtlı olarak en sade hali.

        Kırpılmamış tam geçmiş kullanılır: modelin penceresi sınırlı
        olabilir ama KAYIT hiçbir şey kaybetmez.
        """
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        lines = [f"# Oturum Özeti — {project} ({stamp})\n"]
        for msg in self.session_memory.full_history():
            if msg["role"] == "system":
                continue
            role = "Kullanıcı" if msg["role"] == "user" else "Gövde"
            lines.append(f"**{role}:** {msg['content']}\n")
        return "\n".join(lines)


def _sar(metin: str, genislik: int):
    """Uzun açıklamayı terminale sığdır."""
    kelimeler = metin.split()
    satir, satirlar = "", []
    for kelime in kelimeler:
        if len(satir) + len(kelime) + 1 > genislik:
            satirlar.append(satir)
            satir = kelime
        else:
            satir = (satir + " " + kelime).strip()
    if satir:
        satirlar.append(satir)
    return satirlar
