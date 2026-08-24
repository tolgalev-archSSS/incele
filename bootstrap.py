"""
Başlatma Sırası (Bölüm 7)
--------------------------
main() -> bootstrap() -> 1..8

Bu modül HANGİ parçaların olduğunu değil, hangi SIRAYLA ayağa
kalkacaklarını yönetir. Kullanıcı mesaj yazmadan önce tüm kritik
bileşenler hazır olmalıdır.
"""

import os
from pathlib import Path

from core.arastirma import Arastirmaci, GitHubKaynagi, WebKaynagi
from core.config import PROJECT_ROOT, Config
from core.error_handling import GovdeError
from core.gunluk import Gunluk
from core.olay_akisi import OlayAkisi
from core.girdi import KAYIT as ORGAN_KAYIT
from core.girdi import GirdiKapisi, defterden_organ, organ_olustur
from core.kabul import tara_ve_yerlestir
from core.health_check import check_model_health
from core.io_interface import IOInterface
from core.logging_setup import apply_log_settings, setup_logging
from core.model_client import ModelClient
from core.dispatcher import Dispatcher
from core.kod_alani import KodAlani
from core.kod_hizmeti import KodHizmeti
from core.mcp.kopru import McpKoprusu
from core.node_defteri import NodeDefteri
from core.parca_defteri import ParcaDefteri
from core.node_yurutucu import NodeYurutucu
from core.node_deneme import NodeDenemesi
from core.node_paket import NodePaketleyici
from core.node_uretim import UretimHatti
from core.node_yazar import NodeYazar
from core.tetikleyiciler import TetikDefteri
from core.persistent_memory import PersistentMemory
from core.pipeline import Pipeline
from core.session_memory import SessionMemory

SYSTEM_PROMPT = (
    "Sen 'Gövde' adlı bir sistemin sohbet arayüzüsün. OpenAI'nin GPT-4'ü "
    "ya da başka bir şirketin ürünü DEĞİLSİN — yerel bir dil modeli "
    "üzerine kurulu, kullanıcının kendi makinesinde çalışan bir "
    "asistansın; kimliğini sorulursa böyle açıkla.\n"
    "Elinde, isteğe göre devreye giren 'Node' adlı araçlar olabilir "
    "(dosya okuma, web arama, kod yazma gibi). Hangilerinin şu an kurulu "
    "olduğunu tahmin etme: gövde bir araç kullanılabilir olduğunda onu "
    "sana ayrıca bildirir. Bir isteği karşılayacak aracın olup olmadığından "
    "emin değilsen 'yapamam' deyip geçme; gövdenin sağladığı araç "
    "bilgisine bak, yine de yoksa bunu açıkça söyle."
)


def bootstrap() -> None:
    # 1. Loglama — konfigürasyondan önce, çünkü konfigürasyon hatası da
    #    loglanabilmeli. Dosya boyutu ayarları okunduktan sonra uygulanır.
    logger = setup_logging()
    logger.info("Gövde başlatılıyor...")

    # 1.5 Oturum günlüğü — her açılışta yeni dosya (gunluk/YYYY-AA-GG_SSDD.md),
    #     kapanışta kapanır. govde.log teknik ve döngüseldir; bu kalıcı ve
    #     insan içindir. Açılamazsa gövde yine çalışır.
    # Günlük dizini ortam değişkeniyle taşınabilir: testler gerçek
    # bootstrap()'ı çağırıyor ve varsayılan yol proje klasörünü
    # kirletiyordu. Testin kendi çöpünü temizlemesi, temizlik kodu
    # yazmaktan daha ucuz.
    # Olay akışı: gövdenin ne yaptığını arayüze canlı gösterir.
    # Günlüğe bağlanır — iki ayrı sinyal kaynağı olmasın.
    olay_akisi = OlayAkisi()
    gunluk = Gunluk(
        Path(os.environ.get("GOVDE_GUNLUK_DIR", PROJECT_ROOT / "gunluk")),
        akis=olay_akisi,
    )

    try:
        # 2. Hata Yönetimi -> import edildi, sonraki adımlar bu çerçevede çalışır

        # 3. Konfigürasyon
        config = Config.load()
        apply_log_settings(config.log_max_bytes, config.log_backup_count)
        logger.info("Konfigürasyon yüklendi.")

        # 4. Sağlık Kontrolü — motor sağlayıcı üzerinden (Bölüm 3)
        from core.saglayicilar import olustur as saglayici_olustur

        saglayici = saglayici_olustur(config)
        check_model_health(config, saglayici)

        # 5. Model İstemcisi (tek kapı; arkasındaki motor değişebilir)
        model_client = ModelClient(config, saglayici=saglayici)

        # 6. Oturum İçi Hafıza
        session_memory = SessionMemory(
            system_prompt=SYSTEM_PROMPT,
            max_turns=config.max_turns,
            max_chars=config.max_chars,
        )

        # 6.5 Gövdenin akışı (Bölüm 1) + boş slot (Bölüm 4)
        pipeline = Pipeline(
            model_client=model_client,
            session_memory=session_memory,
            gunluk=gunluk,
        )

        # 7. Kalıcı Hafıza
        persistent_memory = PersistentMemory(base_dir=config.memory_dir)
        persistent_memory.bootstrap()

        # 7.5 Girdi kapısı (Bölüm 17.3). Açık organlar buraya bağlanır;
        #     hiçbiri açık değilse kapı devre dışı kalır.
        # Organ keşfi girdi kapısından ÖNCE olmalı: kapı hangi
        # organları bağlayacağını buradan öğrenir.
        parca_defteri = ParcaDefteri()

        # 7.4.5 Kabul (Bölüm 65). Dışarıda yazılmış, türü belirtilmemiş
        # dosyalar `kabul/` klasöründe bekler — organ/node/plugin
        # taramalarından ÖNCE çalışmalı ki bu açılışta kabul edilenler
        # aynı taramada görünsün.
        kabul_sonuclari = tara_ve_yerlestir(PROJECT_ROOT / "kabul", PROJECT_ROOT)
        for sonuc in kabul_sonuclari:
            if sonuc.tasindi_mi:
                print(f"  … kabul: '{sonuc.dosya}' {sonuc.tur} olarak tanındı ve kuruldu")
            else:
                print(f"  … kabul: '{sonuc.dosya}' reddedildi — {'; '.join(sonuc.sorunlar)}")

        parca_defteri.organlari_tara(PROJECT_ROOT / "organlar")

        girdi_kapisi = GirdiKapisi()
        tum_organlar = list(ORGAN_KAYIT) + [
            a for a in parca_defteri.organlar if a not in ORGAN_KAYIT
        ]
        for ad in tum_organlar:
            if not config.organ_acik(ad):
                continue
            organ = organ_olustur(ad) or defterden_organ(ad, parca_defteri)
            if organ is None:
                logger.warning(
                    "'%s' organı ayarlarda açık ama henüz kurulmadı — atlanıyor.", ad
                )
                continue
            girdi_kapisi.organ_ekle(organ)

        # 7.6 Node defteri: nodes/ klasörü taranır. Bugün hiçbir Node
        #     çalıştırılmaz — Dispatcher yok. Defter yalnızca hazır durur.
        node_defteri = NodeDefteri()
        # İki klasör taranır (bkz. core/node_paket.py):
        #   nodes/         gelen kutusu — yeni yazılan/atılan Node'lar
        #   nodes_kurulu/  kurulu Node'lar (künyeli, paketten gelmiş)
        # Öncelik: KURULU olan kazanır (B-07). Gelen kutusu geçici bir
        # alandır; künyeli ve onaylanmış bir Node'un oradaki bir dosyayla
        # sessizce ezilmesi sezgiye aykırıydı.
        node_defteri.klasoru_tara(PROJECT_ROOT / "nodes", oncelik=0)
        node_defteri.klasoru_tara(PROJECT_ROOT / "nodes_kurulu", oncelik=10)

        # Plugin'ler Node'lardan SONRA taranır: bağımlılık kontrolü
        # kayıtlı Node adlarını ister.
        parca_defteri.pluginleri_tara(
            PROJECT_ROOT / "pluginler",
            node_adlari=[n.ad for n in node_defteri.nodelar],
        )


        # 7.65 MCP sunucuları: hazır araçlar otomatik Node'a çevrilir.
        #      Her sunucu varsayılan kapalı; yazma araçları izin ister.
        mcp_koprusu = McpKoprusu(
            tanimlar=config.mcp_sunucular, izinler=config.mcp_izinler
        )
        mcp_koprusu.bagla(node_defteri)

        # 7.66 Node yazar: ağır model taslak yazar, onayı insan verir.
        node_yazar = NodeYazar(
            nodes_kok=PROJECT_ROOT / "nodes",
            model_client=model_client,
            dogrudan=config.node_dogrudan,
            kurallar_yolu=PROJECT_ROOT / "NODE_YAZMA.md",
            ek_dizinler=[PROJECT_ROOT / "nodes_kurulu"],
        )

        # 7.67 Node paketleyici: zip'ten kurma, paketleme, kaldırma.
        node_paketleyici = NodePaketleyici(
            gelen_kutusu=PROJECT_ROOT / "nodes",
            kurulu_dizin=PROJECT_ROOT / "nodes_kurulu",
            kurallar_yolu=PROJECT_ROOT / "NODE_YAZMA.md",
            paket_dizini=PROJECT_ROOT / "paketler",
            kurulmus_dizin=PROJECT_ROOT / "kurulmus_zipler",
        )

        # 7.68 Üretim hattı: /node yaz sürecinin tamamı. Durum makinesi
        #      olduğu için terminal de tarayıcı da aynı hattı sürebilir.
        # Hazır çözüm araştırması. Ağ erişimi yoksa aramalar sessizce
        # boş döner ve üretim normal sürer — arama bir kolaylık,
        # ön koşul değil.
        arastirmaci = Arastirmaci(
            kaynaklar=[GitHubKaynagi()],
            # "Derin ara" işaretliyken genel web araması da devreye
            # girer: GitHub yalnızca açık kaynak depoları görür.
            derin_kaynaklar=[WebKaynagi()],
            model_client=model_client,
        )

        uretim_hatti = UretimHatti(
            node_yazar=node_yazar,
            node_defteri=node_defteri,
            deneme=NodeDenemesi(proje_kok=PROJECT_ROOT),
            model_client=model_client,
            hafiza=persistent_memory,
            arastirmaci=arastirmaci,
            proje_kok=PROJECT_ROOT,
        )

        # 7.7 Tetikleyiciler: kullanıcının kendi yazdığı kurallar.
        tetik_defteri = TetikDefteri()
        tetik_defteri.yukle(PROJECT_ROOT / "tetikleyiciler.yaml")

        # 7.75 Kod alanı: yazma izninin sınırı. Dizin ayarlı değilse kod
        #      yazma çalışmaz — sessizce değil, anlaşılır bir mesajla.
        kod_alani = None
        if config.kod_dizini:
            kod_alani = KodAlani(
                kok=config.kod_dizini,
                kip=config.kod_kip,
                cikti_kok=config.cikti_dizini,
                git_zorunlu=config.git_zorunlu,
                azami_dosya_boyutu=config.azami_dosya_boyutu,
            )
        kod_hizmeti = KodHizmeti(
            alan=kod_alani,
            kodlayici_adi=config.kodlayici,
            agir_model=config.agir_model,
            ollama_host=config.ollama_host,
        )

        # 7.75 Node yürütücüsü: kurulu Node'lar ayrı süreçte, zaman
        #      aşımıyla çalışır (B-01). Kapatılabilir.
        node_yurutucu = None
        if config.node_ayri_surec:
            node_yurutucu = NodeYurutucu(
                proje_kok=PROJECT_ROOT,
                model_client=model_client,
                kod_hizmeti=kod_hizmeti,
                zaman_asimi=config.node_zaman_asimi,
            )

        if kod_alani is None:
            # kod_yaz Node'u kayıtlı ve menüde görünüyor ama kaynak dizin
            # ayarlanmadan çalışamaz. Sessiz kalmak, kullanıcıyı Node
            # bozuk sanmaya iter.
            logger.info(
                "Kod dizini ayarlı değil — kod yazma Node'u çalışmayacak. "
                "config.yaml -> kod.dizin ile ayarlayabilirsiniz."
            )

        # 7.8 Dispatcher — slot'a takılır (Bölüm 17.1). Gövdenin akışı
        #     değişmez; kapatılırsa gövde saf sohbet olarak çalışır.
        dispatcher = None
        if config.dispatcher_acik:
            dispatcher = Dispatcher(
                model_client=model_client,
                node_defteri=node_defteri,
                tetik_defteri=tetik_defteri,
                azami_adim=config.azami_adim,
                aday_sayisi=config.aday_sayisi,
                eylem_fiilleri=config.eylem_fiilleri,
                kod_hizmeti=kod_hizmeti,
                bildir=lambda mesaj: print(f"  … {mesaj}"),
                yurutucu=node_yurutucu,
                gunluk=gunluk,
                # Bölüm 58: Plugin'ler artık Node'la aynı aday havuzunda
                # doğal dille tetiklenebiliyor.
                parca_defteri=parca_defteri,
            )
            pipeline.register_slot_handler(dispatcher)

        # 8. Giriş/Çıkış Arayüzü
        io_interface = IOInterface(
            pipeline=pipeline,
            session_memory=session_memory,
            persistent_memory=persistent_memory,
            max_summary_chars=config.max_summary_chars,
            config=config,
            girdi_kapisi=girdi_kapisi,
            node_defteri=node_defteri,
            node_yazar=node_yazar,
            node_paketleyici=node_paketleyici,
            uretim_hatti=uretim_hatti,
            gunluk=gunluk,
            mcp_koprusu=mcp_koprusu,
            tetik_defteri=tetik_defteri,
            kod_hizmeti=kod_hizmeti,
            node_yurutucu=node_yurutucu,
            olay_akisi=olay_akisi,
            parca_defteri=parca_defteri,
        )

    except GovdeError as exc:
        logger.error("Gövde ayağa kalkamadı: %s", exc)
        print(f"\nGövde başlatılamadı: {exc}\n")
        print(
            "Kontrol listesi:\n"
            "  1) Ollama çalışıyor mu?      ollama serve\n"
            "  2) Model indirilmiş mi?      ollama pull llama3\n"
            "  3) Adres doğru mu?           config.yaml -> model.host\n"
        )
        return

    logger.info("Tüm bileşenler hazır. Kullanıcı girişine açılıyor.")
    try:
        io_interface.run()
    finally:
        mcp_koprusu.durdur()
    logger.info("Gövde kapandı.")
