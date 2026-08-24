# Gövde Mimarisi Tasarım Kararları — Ek Bölüm
## Bağlanma Noktaları ve Model Seçimi (Üçüncü Tur)

---

# 0. Bu Dokümanın Yeri

Bu doküman, "Dispatcher Netleştirmeleri" dokümanının (Bölüm 11-16)
devamıdır. Orada açık bırakılan ve kodda karşılığı olmayan noktalar
burada netleşir. Önceki dokümanlar gibi bu da kod anlatmaz, kararı
kayıt altına alır.

Bu kararların hiçbiri "Önce Gövde" sırasını (Bölüm 2) değiştirmez.
Dispatcher ve Node sistemi hâlâ inşa edilmemiştir.

---

# 17. Dispatcher Gövdeye Nereden Bağlanır

## 17.1 Karar

Dispatcher, slot'a takılan bir `SlotHandler` olarak bağlanır. Gövdenin
akışı (Bölüm 1) değişmez, Pipeline'ın yerini almaz.

Gerekçe: Bölüm 4 "gövdenin akışı bozulmaz" der. Dispatcher'ı slot'a
takmak bu sözü tutar ve geri dönüşü ucuzdur — yanlış çıkarsa yalnızca
takılan parça sökülür, gövdeye dokunulmamıştır.

## 17.2 Slot Artık Bir Listedir

Tek bir handler yerine sıralı bir zincir kabul edilir. Aksi halde
Dispatcher slot'un tek sakini olur ve yanına bir organ eklenemezdi.

- `before_model` kayıt sırasıyla çalışır. İlk metin dönen zinciri keser
  ve model çağrılmaz.
- `after_model` ters sırayla çalışır; dıştaki sarmalayıcı en son söz
  sahibidir.

Bu değişiklik kodda yapılmıştır. Slot hâlâ boştur.

## 17.3 İki Tür Organ — Ayrı Kapılar

Bölüm 5 organı "dışarıdan içeriye" diye tanımlar. Slot ise istek
yolundadır: yalnızca kullanıcı mesaj gönderdiğinde çalışır. Bu yüzden
organların hepsi slot'a takılamaz.

| | Sorulunca bakan organ | Sürekli dinleyen organ |
|---|---|---|
| Örnek | "ekranda ne var?" | mikrofon |
| Ne zaman çalışır | istek geldiğinde | kendiliğinden |
| Nereye bağlanır | **slot** | **girdi kapısı** |
| Ne yapar | `ctx.extra_context`'e yazar, `None` döner | bir turu kendisi başlatır |

Girdi kapısı yeni bir kavram değildir: bugün o kapının tek sakini
terminaldir (`io_interface`). Yani terminal, gövdenin ilk organıdır.
İkinci bir girdi kaynağı eklendiğinde aynı kapıya bağlanır.

**Kural:** sürekli çalışan bir organ kendi thread'inde çalışır, istek
yoluna konmaz. İstek yoluna konursa kullanıcı mesaj yazarken organı
beklemek zorunda kalır. Bu ayrım, "birkaç organ aynı anda çalışırsa
kasar mı" sorusunun cevabıdır: mimarîden kasma gelmez, sürekli işi
yanlış kapıya koymaktan gelir.

## 17.4 Kapsam Dışı

Girdi kapısının çoklu kaynak alacak hale getirilmesi **şimdi
yapılmaz** — ortada bir organ yoktur. Karar kayıtlıdır, inşaat
sırası değişmemiştir.

---

# 18. Model Seçimi ve Ağırlık Kaydı

## 18.1 Karar

`config.yaml` tek bir model yerine bir **model listesi** taşır. Her
girdi bir ad ve bir ağırlık (`hafif` / `agir`) içerir. Ayrıca hangi
modelin açılışta aktif olacağı belirtilir.

```yaml
model:
  aktif: "llama3"
  liste:
    - ad: "llama3"
      agirlik: hafif
    - ad: "qwen2.5-coder:14b"
      agirlik: agir
```

Ağırlık alanı bugün hiçbir işe yaramaz — Bölüm 15'in ağırlık
sisteminin bekleyeceği yerdir. Dispatcher geldiğinde `config.hafif_model`
ve `config.agir_model` hazır bulunacaktır.

## 18.2 Kurulu Model Listesi Elle Tutulmaz

Kullanıcıya gösterilen liste config'den değil, **Ollama'nın kendisinden**
çekilir (`/api/tags`). Config yalnızca ağırlık bilgisini ve varsayılanı
taşır. Böylece kullanıcının indirdiği yeni bir model, config'e hiçbir
şey yazmadan görünür olur.

## 18.3 Bugünkü Arayüz: `/model`

Ayarlar ekranı henüz yoktur (arayüz terminaldir). Bugünkü karşılığı:

- `/model` — Ollama'da kurulu modelleri listeler, aktif olanı işaretler,
  config'deki ağırlığı gösterir.
- `/model <ad>` — bu oturum için aktif modeli değiştirir. Kurulu
  olmayan bir model reddedilir.

İleride bir ayarlar ekranı geldiğinde aynı iki kaynağı (Ollama'nın
listesi + config'in ağırlıkları) kullanır; mekanizma değişmez, yalnızca
gösterim değişir.

## 18.4 Kalıcılık Kararı

`/model` ile yapılan değişiklik **yalnızca o oturum içindir**. Kalıcı
varsayılan `config.yaml`'daki `model.aktif` alanıdır.

Gerekçe: seçimi programın kendisine yazdırmak, config.yaml'ı yeniden
üretmeyi ve tüm yorum satırlarını kaybetmeyi gerektirirdi. İkinci bir
ayar dosyası ise iki gerçeklik kaynağı demektir. İkisi de tek bir
oturumluk rahatlık için fazla bedeldir.

---

# 19. Hâlâ Açık Olan Tek Nokta

**Node kaydı nerede yaşar?** Bir Node'un dosyada nasıl duracağı,
Dispatcher'ın onu nasıl bulacağı, `tetik_ifadesi` alanının (Bölüm 12.2)
nereye yazılacağı henüz kararlaştırılmamıştır. Bu karar verilmeden
Dispatcher inşasına başlanmaz.

Bunun dışında Dispatcher için gereken her şey hazırdır:

| Gereken | Durum |
|---|---|
| Bağlanma noktası | Karar verildi (17.1), slot liste oldu |
| Hafif/ağır model ayrımı | Config'de var (18.1) |
| Karar Modu kapısı | `ModelClient.decide()` — yazılacak, tasarımı 11.1'de net |
| Node kaydı | **Açık** |

---

# 20. Motor Değiştirilebilirliği (Ollama Ölürse)

## 20.1 Sorun

Bölüm 3 "motor değişebilir ama sözleşme sabit kalır" der. Ama kod
Ollama'ya yapışıktı: uç nokta adresleri, istek gövdesinin biçimi, akış
yanıtının çözümlenmesi `model_client.py` içindeydi. Ollama ölse ya da
daha iyisi çıksa, değiştirilecek yer gövdenin göbeğiydi.

## 20.2 Karar

Motorlar ayrı bir pakete taşınır: `core/saglayicilar/`.

```
Gövde ──► ModelClient (sabit kapı) ──► Saglayici ──► motor
                                          │
                                          ├── ollama.py
                                          └── (ileride başkaları)
```

`ModelClient` artık motora özgü tek bir satır içermez. Ollama'ya ait
her şey — adresler, `format: json`, etiket biçimi ('llama3' vs
'llama3:latest') — yalnızca `saglayicilar/ollama.py` içindedir.

Sözleşme dört maddedir: `saglik_kontrolu`, `modeller`, `sohbet`, `karar`.

## 20.3 Motor Değiştirme Yordamı

1. `core/saglayicilar/` altına yeni dosya, sözleşmeyi uygulayan sınıf.
2. `saglayicilar/__init__.py` içindeki `KAYIT` sözlüğüne bir satır.
3. `config.yaml` -> `model.saglayici: "yeni_motor"`

Gövdenin geri kalanına dokunulmaz: `Pipeline`, `IOInterface`, hafıza,
slot, hepsi aynı kalır. Doğrulaması testtedir — sahte bir motorla
`ModelClient` sorunsuz çalışır.

## 20.4 Karar Modu Kapısı Açıldı

`ModelClient.decide()` eklendi (Bölüm 11.1): konuşma geçmişinden
bağımsız, JSON isteyen, kullanıcıya gösterilmeyen çağrı. Sohbet Modu
ile aynı çağrıda birleştirilmez (11.2). Bugün çağıran yoktur;
Dispatcher'ı bekler.

---

# 21. Model Seçiminin Kalıcılığı — 18.4'ün Düzeltilmesi

## 21.1 Önceki Karar Geri Alındı

Bölüm 18.4'te "`/model` seçimi yalnızca o oturum içindir" denmişti.
Bu yanlıştı: kullanım biçimi "bir kere seç, unut; üç ay sonra yeni
model çıkınca ayarlardan değiştir" şeklindedir. Her oturumda yeniden
seçmek bu biçime aykırıdır.

## 21.2 İki Dosya, İki Sahip

Config.yaml'a program yazsaydı bütün açıklama satırları silinirdi. Bu
yüzden ikinci bir dosya vardır ve sahipleri nettir:

| Dosya | Kim yazar | Ne tutar |
|---|---|---|
| `config.yaml` | insan | varsayılanlar, sistem ayarları, açıklamalar |
| `ayarlar.yaml` | program (`/model`, `/organ`) | kullanıcının seçimi |

Öncelik: ortam değişkeni > `ayarlar.yaml` > `config.yaml` > varsayılan.

Bu "iki gerçeklik kaynağı" değildir; klasik varsayılan/override
düzenidir ve hangi dosyayı kimin yazdığı her zaman bellidir.
`ayarlar.yaml` bozuksa gövde açılır, varsayılanlara düşer.

## 21.3 İki Rol, İki Model

Ağırlıklı model listesi yerine iki rol tutulur — kullanım biçimi
"bir hafif, bir ağır" olduğu için liste gereksiz karmaşıklıktı.

```yaml
model:
  hafif: "llama3"        # sohbet ve karar üretimi
  agir: "qwen2.5-coder"  # derin işler — Dispatcher'ı bekliyor
```

`/model hafif <ad>` ve `/model agir <ad>` ile değiştirilir, seçim
kalıcıdır. Kurulu model listesi motordan çekilir, config'den değil.

---

# 22. Mikrofon — Tasarım Yapıldı, Kurulum Yapılmadı

## 22.1 Kapı Açıldı

Bölüm 17.3'te tarif edilen girdi kapısı inşa edildi
(`core/girdi.py`). Sürekli dinleyen bir organ artık bir tura kendisi
başlatabilir; terminal de aynı kapının bir sakinidir.

**Kritik davranış:** hiçbir organ açık değilse kapı tamamen devre dışı
kalır ve okuma doğrudan terminalden yapılır — fazladan tek bir thread
bile açılmaz. Yani bugünkü davranış birebir aynıdır. Risk, ancak bir
organ açıldığında ortaya çıkar.

## 22.2 Varsayılan Kapalı

```yaml
organlar:
  mikrofon: false
```

`/organ` ile listelenir, `/organ mikrofon ac` ile açılır, seçim
kalıcıdır.

## 22.3 Organ Henüz Kurulmadı

Mikrofon organının kendisi (ses yakalama + çözümleme) yazılmamıştır.
Ayar açılabilir; gövde açıkça "tasarlandı, henüz kurulmadı" der ve
organ eklendiği gün kendiliğinden devreye girer.

Bu bilinçlidir: ses çözümleme bir bağımlılık ve bir model seçimi
gerektirir; ikisi de Bölüm 6'nın kapsam dışı listesindedir. Kapı
hazır, organ sonra.

## 22.4 Dayanıklılık Kuralı

Bir organ başlatılırken patlarsa gövde düşmez — hata loglanır, diğer
organlar ve terminal çalışmaya devam eder. Doğrulaması testtedir.

---

# 23. Node Kaydı — Açık Kalan Son Karar

## 23.1 Node'lar `nodes/` Klasöründe Yaşar

Dosya başına bir Node. Açılışta klasör otomatik taranır, `Node` alt
sınıfları bulunur, denetlenir, kaydedilir. Ayrı bir kayıt satırı
yazılmaz.

Kod ve tanım **aynı dosyadadır**. `tetik_ifadesi` ayrı bir yaml'da
dursaydı, kod değişince tanım güncellenmez ve ikisi zamanla birbirinden
koparadı — klasik kayma sorunu.

Bozuk bir Node gövdeyi düşürmez: reddedilir, sebebi kaydedilir, `/node`
komutunda görünür. Bu, organlarda kullanılan desenin aynısıdır.

## 23.2 Girdi Dispatcher'ın JSON'undan Gelir

Node'a düz metin geçilseydi, her Node kendi girdisini ayrıştırmak
zorunda kalır — yani her Node'un içinde küçük bir metin ayrıştırıcı
olurdu. Onun yerine:

- Node ne beklediğini `parametreler` alanında ilan eder.
- Dispatcher, zaten ürettiği Karar Modu JSON'unda (Bölüm 11.1) bu
  alanları doldurur.
- `girdi.metin` ise kullanıcının isteği ya da zincirdeki bir önceki
  Node'un çıktısıdır.

Bu alan önceki dokümanlarda yoktu; Node zincirleme (Bölüm 14) pratikte
çalışsın diye eklendi.

## 23.3 Ağırlık Artık Uygulanan Bir Kural

Node kendi modelini seçemez. `baglam.modele_sor()` her zaman Node'un
kendi ağırlığındaki modeli kullanır; `NodeBaglam` içinde model seçme
yolu yoktur. Bölüm 15'in ağırlık sistemi böylece bir temenni olmaktan
çıkıp uygulanan bir kural haline gelir.

## 23.4 Gerekçe Denetimi İki Sertliktedir

Bölüm 15.3 gerekçeyi zorunlu kılıyordu ama bu bir yorum satırı
temennisiydi. Artık kayıt anında denetleniyor:

| Durum | Sonuç | Neden |
|---|---|---|
| Gerekçe yok ya da bir iki kelime | **Kaydedilmez** | Nesnel kontrol, yanlış pozitifi yok. Göz ardı edilebilen bir uyarı çapa değildir. |
| Gerekçe var ama soyut | Kaydedilir, **uyarılır** | Sezgisel kontrol yanılabilir; Node'u sessizce düşürmesi kabul edilemez. |

Nesnel olanda sert, tahmine dayalı olanda yumuşak. "Node'um neden
çalışmıyor" sorusu `/node` çıktısında tek bakışta cevaplanır.

## 23.5 Ön Eleme Defterin Sorumluluğudur

`defter.adaylar(istek, k)` — Bölüm 12.3'teki iki aşamalı seçimin
birinci aşaması. Model çağrılmaz. Dispatcher yöntemin ne olduğunu
bilmez: bugün kelime örtüşmesi, yarın embedding. Yöntem güçlenir,
mimari değişmez.

## 23.6 Node Kapsamı Dar Tutuldu

`NodeBaglam` kasıtlı olarak dardır: Node oturum hafızasını görmez, başka
Node'ları görmez, gövdenin durumunu değiştiremez. Yeni bir yetki ancak
gerçek bir Node ihtiyaç duyduğunda eklenir.

---

# 24. Artık Açık Karar Kalmadı

Dispatcher inşası için gereken her şey karar altına alınmış ve
kodda yeri açılmıştır:

| Gereken | Durum |
|---|---|
| Bağlanma noktası | Slot'a takılır, slot zincir (17.1, 17.2) |
| Hafif/ağır model | `config.hafif_model` / `config.agir_model` (21.3) |
| Karar Modu kapısı | `ModelClient.decide()` (20.4) |
| Node kaydı | `nodes/` + `NodeDefteri` (23.1) |
| Node girdi biçimi | Dispatcher JSON'u parametreleri doldurur (23.2) |
| Ön eleme | `defter.adaylar()` (23.5) |
| Zincir kuralları | En fazla 5 adım, hata şeffaf raporlanır (14.2, 14.3) |

Sıradaki iş Dispatcher'ın kendisidir.

---

# 25. Dispatcher — İnşa Edildi

## 25.1 Tetiklenme: Üç Yol

Bölüm 12'de "Dispatcher bir isteği nasıl karşılar" sorusu açık kalmıştı.
Karar: **üç yol, ve ilkinde model hiç düşünmez.**

1. **Tetikleyici yolu.** Kullanıcının kendi yazdığı kural eşleşirse o
   Node doğrudan çalışır. Karar Modu ÇAĞRILMAZ. Anında, ucuz,
   öngörülebilir.
2. **Karar yolu.** Cümlede bir eylem fiili varsa iki aşamalı seçim
   çalışır (ön eleme → Karar Modu).
3. **Sohbet.** Hiçbiri tutmazsa mesaj normal akar.

Üçüncü yol olmasaydı her "nasılsın" mesajı iki model çağrısına çıkardı.
Eylem fiili kapısı, karar modelini yalnızca gerektiğinde uyandırır.

## 25.2 Tetikleyici Dosyası Kullanıcınındır

`tetikleyiciler.yaml` insan tarafından yazılır, tek cümlelik kurallardan
oluşur, `{kalan}` ile parametre alır. Böylece kullanıcı kendi komutunu
tek satırda tanımlayabilir ve o komut model yorumuna hiç bırakılmaz.

Bu, 12.6'daki temel sınırlamanın da panzehiridir: Dispatcher'ın kalitesi
modelin davranışına bağlıdır, ama kritik ve sık kullanılan işler
tetikleyici yoluyla model kararının tamamen dışına çıkarılabilir.

Eşleştirme ayrıntıları: cümlenin başında aranır, Türkçe karakter ve
büyük/küçük harf farkı yok sayılır, uzun ifade önce denenir, `{kalan}`
orijinal metinden alınır (sadeleştirilmiş halinden değil — yoksa dosya
yollarındaki noktalar bozulurdu).

## 25.3 Geçersiz Plan: Bir Kez Daha, Sonra Sohbet

Model bozuk JSON, uydurma Node adı ya da sınırı aşan zincir döndürürse
plan reddedilir ve **bir kez daha** sorulur. Yine olmazsa sessizce
sohbete düşülür — kullanıcıya teknik bir hata gösterilmez, çünkü bu
onun hatası değildir.

## 25.4 Yeniden Planlama: Node İster (Bölüm 13.3)

Karar: bir Node `YenidenPlanla` istisnası fırlatarak planın geçersiz
kaldığını bildirir. Dispatcher yeniden planlar.

Neden "şimdilik olmasın" seçilmedi: bu, Node sözleşmesini sonradan
değiştirmeyi gerektirirdi. Node'lar yazılmaya başladıktan sonra
sözleşme değiştirmek, baştan beri kaçındığımız pahalı değişiklik
türüdür. Sözleşmeye eklenen şey bir istisna sınıfından ibarettir.

Neden "Dispatcher her adımdan sonra değerlendirsin" seçilmedi: bu
Bölüm 13.1'e aykırıdır — her adımda bir karar çağrısı demek, önden tek
seferlik planlama ilkesinin ölmesi demektir.

Yeniden planlama adım bütçesinden düşülür (14.4), böylece sınır
dolanılamaz. Testte doğrulanmıştır.

## 25.5 Referans Node'lar

`dosya_oku` ve `metin_ozetle` yazıldı. Amaçları yetenek eklemek değil,
Dispatcher'ı gerçek bir zincire karşı denemeyi mümkün kılmak: ikisi
zincirlenebilir, ikisi de tehlikesiz, ikisi de yeni bağımlılık
getirmiyor.

## 25.6 Bilinen ve Kabul Edilen Sınır

Dispatcher, kalitesi kod doğruluğuna değil **model davranışına** bağlı
olan ilk bileşendir. Sahte model her zaman geçerli JSON döndürür; bu
yüzden testler boruların doğru bağlandığını doğrular, modelin doğru
Node'u seçtiğini doğrulayamaz. Karar prompt'u gerçek model karşısında
ayarlanacaktır. Tetikleyici yolu bu belirsizliğin dışında kalır.

---

# 26. Kod Yazma — "Aider Gerekli mi?" Sorusunun Cevabı

## 26.1 Soru Yanlış Sorulmuştu

"Aider kullanalım mı" bir kez verilip bağlanılacak bir karar gibi
görünüyordu. Karar: soruyu **geri dönülebilir** hale getirmek.

Kod yazma TEK bir Node'dur; arkasındaki uygulayıcı
`core/kodlayicilar/` altında değiştirilebilir — Ollama'yı
`saglayicilar/` altına aldığımız desenin aynısı (Bölüm 20). İkisi de
yazıldı: `ici` (kendi minimal halimiz, bağımlılık yok) ve `aider`.
Seçim `config.yaml -> kod.kodlayici`.

Böylece "olsa ne olur olmasa ne olur" sorusu deneyle cevaplanabilir hale
geldi: `ici` ile başlanır, yerel modelin nerede tıkandığı görülür,
gerekirse `aider`'a geçilir. Node sözleşmesi değişmez.

## 26.2 Aider Beyin Değil El

Aider kendi başına bir ajandır: kendi döngüsü, kendi model yönetimi,
kendi geçmişi. Bu gövdeye ikinci bir kafa olarak girmesi istenmez.
Bu yüzden yalnızca tek seferlik ve etkileşimsiz çağrılır
(`--message`, `--yes-always`, `--no-auto-commits`) — "bir işi başlatır
ve bitirir" tanımına böyle uyar.

Aider'dan alınan: düzenleme biçimi dayanıklılığı, repo bağlamı.
Aider'a bırakılmayan: hangi işin yapılacağı kararı (Dispatcher'ın işi)
ve commit (gövde atar, böylece geri alma noktası uygulayıcıya göre
değişmez).

## 26.3 Yazma İzni: Dar ve git Zorunlu

Kod yazan Node, diske yazan ilk Node'dur. `NodeBaglam`'ın kasıtlı
darlığı kuralı gereği (yeni yetki ancak gerçek bir Node ihtiyaç
duyduğunda eklenir) bağlam bir alan kadar genişletildi: `baglam.kod`.

Sınır `core/kod_alani.py` içindedir:

- Yalnızca ayarlı kod dizini içine yazılır. `..`, mutlak yol ve
  sembolik bağ ile kaçış reddedilir (testte doğrulandı).
- Dizin git deposu olmalı ve **temiz** olmalı. Kirliyse iş başlamaz —
  kullanıcının commit'lenmemiş işi asla riske atılmaz.
- İş sonunda commit atılır; geri alma `git revert <hash>`.
- Dizin ayarlanmamışsa hiçbir şey yazılmaz.

`git_zorunlu: false` ile kapatılabilir ama varsayılan açıktır: geri
alınamayan bir kod düzenlemesi kabul edilemez.

## 26.4 Hepsi ya Hiçbiri

İç kodlayıcı blokları önce bellekte dener; biri bile tutmazsa hiçbir
dosyaya dokunmaz. Yarım düzenlenmiş dosya bırakmak, hiç düzenlememekten
kötüdür.

## 26.5 Ollama Bağlam Kırpma Tuzağı

Ollama modelin bağlamını varsayılan olarak küçük tutar ve aşan kısmı
sessizce kırpar. Kod düzenlerken bu, dosyanın yarısını görmeyen modelin
yarısını silmesi demektir. `model.num_ctx` artık açıkça gönderiliyor
(varsayılan 16384).

Bu, sohbet için de doğru ama kod yazmada felakete dönüşen bir ayardı;
kod yazma gündeme gelmeden fark edilmemişti.

## 26.6 Ağır Model Şartı

Kod yazma ağır model ister ve `agir` yuvası boştur. Sohbette kod sorusu
cevaplamak ile bir kodlama ajanını sürüklemek farklı işlerdir; llama3
ikincisinin modeli değildir. Ağır model seçilmemişse gövde kod yazmayı
denemez, ne gerektiğini söyler (`/kod` çıktısında öneriyle birlikte).

## 26.7 Doğrulama

Aider sarmalayıcısı SAHTE bir aider betiğine karşı test edildi: argüman
kurgusu (`--message`, `--yes-always`, `--no-auto-commits`, `--file`,
`ollama_chat/<model>`), hata yolu ve değişiklik tespiti gerçekten
sınandı. Gerçek aider kurulu değil, dolayısıyla aider'ın kendi
davranışı değil, bizim sarmalayıcımız doğrulanmış oldu.

---

# 27. Kod Çıktısı: git Yerine Ayrı Klasör

## 27.1 Karar

Varsayılan kip değişti. Kod yazma artık **orijinal dosyalara hiç
dokunmuyor**: sonuç, kullanıcının belirlediği çıktı dizininde zaman
damgalı bir klasöre yazılıyor.

    /govde_cikti/2026-07-30_082108/hesap.py

Önceki tasarımda güvence git'ten geliyordu (temiz depo şartı + otomatik
commit). Yeni tasarımda güvence **orijinale dokunmamaktan** geliyor.
Geri alacak bir şey yok, dolayısıyla git bir ön koşul değil.

## 27.2 Neden Daha İyi

- Kaynak bir git deposu olmak zorunda değil. Çoğu klasör değildir.
- Kullanıcının commit'lenmemiş işi artık iş başlamasını engellemiyor —
  çünkü ona dokunulmuyor.
- Depo geçmişi gövdenin ürettiği commit'lerle kirlenmiyor.
- Sonuç beğenilmezse yapılacak bir şey yok: klasör silinir.
- Her iş kendi klasöründe olduğu için iki iş birbirini ezmiyor ve
  doğal bir deneme geçmişi oluşuyor.

## 27.3 'yerinde' Kipi Korundu

Kaldırılmadı, yalnızca varsayılan olmaktan çıktı. O kipte git hâlâ
zorunlu: temiz depo şartı ve otomatik commit aynen geçerli. Kullanıcı
bilinçli olarak seçerse yerinde düzenleme yapılır.

## 27.4 Aider git'e Hiç Bulaşmıyor

Aider yerinde düzenleyen bir araçtır. Çıktı kipinde dosyalar önce çıktı
klasörüne kopyalanıyor ve aider o kopyalara `--no-git` ile
çalıştırılıyor. Böylece aider ne depo arıyor, ne commit atıyor. Testte
doğrulandı: iş sonunda deponun HEAD'i aynı commit'te kalıyor ve orijinal
dosya değişmemiş oluyor.

## 27.5 Tek Yeni Kural

Çıktı dizini kaynak dizinin **içinde olamaz**. Olsaydı, üretilen
dosyalar bir sonraki işte kaynak sanılır ve çıktı kendini beslemeye
başlardı. Denetleniyor ve anlaşılır bir hatayla reddediliyor.

---

# 28. Node Mekanizması — Kaynak, Yazım ve İzin

## 28.1 MCP Adaptörü Kuruldu

Node'ları tek tek yazmak zorunlu değil. MCP (Model Context Protocol) dış
araç çağırmanın fiilî açık standardı; dosya sistemi, git/GitHub,
Postgres, tarayıcı, Slack gibi yüzlerce hazır sunucu var ve hiçbiri
bulut modeli gerektirmiyor.

Karar: MCP araçları **otomatik olarak Node'a çevrilir**. Node
sözleşmesi zaten bir MCP araç şemasının aynısı olduğu için köprü
mekanikti (`ad`↔`name`, `aciklama`↔`description`,
`parametreler`↔`inputSchema.properties`).

**Bağımlılık eklenmedi.** Protokol JSON-RPC 2.0 ve yerel sunucular stdio
kullanıyor; `subprocess` + `json` yeterli. MCP SDK'sına gerek kalmadı,
iki paketlik bağımlılık listesi bozulmadı.

## 28.2 MCP'nin Getirmediği Alanlar

MCP araçları düz araçlardır; `agirlik` ve `gerekce` gövdenin icadıdır.

- `agirlik` → sunucu bazında config'den (`mcp.sunucular.<ad>.agirlik`).
- `gerekce` → otomatik "MCP sunucusundan geldi: `<sunucu>/<arac>`".
  Bu somut bir ifadedir (nereden geldiğini söyler), dolayısıyla 15.3'ün
  soyut-gerekçe yasağını ihlal etmez.
- `tetik_ifadesi` → uzun `description`'ın ilk cümlesinden türetilir.

Ama `/node` listesinde ithal Node'lar **ayrı işaretlenir**. Elle
yazılmış Node ile ithal Node aynı şey değildir; bu ayrımın görünür
kalması gerekir.

## 28.3 MCP Yazma Araçları Kilitli Gelir

**Kritik gerçek:** MCP sunucuları gövdenin `kod_alani` sınırını
tanımaz, kendi yetkileriyle çalışırlar. Çıktı kipi, git güvencesi,
izinli kök — hiçbiri onlara uygulanmaz.

Karar: her sunucu varsayılan kapalı; yazma/silme yetkili araçlar
kayıtlıdır ama **kilitlidir** ve `/mcp izin <arac>` ile tek tek
açılır (seçim kalıcı).

"Sadece okuma araçları alınsın" seçilmedi: kalıcı bir tavan koyar ve
MCP'yi gerçek iş için işe yaramaz hale getirir. "Hepsi açık"
seçilmedi: `kod_alani` sınırıyla, git güvencesiyle ve organların kapalı
gelmesiyle çelişir.

Sınıflandırma sezgiseldir (İngilizce ve Türkçe kökler, şemadaki
`readOnlyHint`/`destructiveHint` ipuçları). **Emin olunamayan araç
yazma sayılır** — yanılma yönü kasıtlı olarak güvenli tarafa doğrudur.

Test sırasında gerçek bir kusur çıktı: ilk sürüm yalnızca İngilizce
köklere bakıyordu ve `dosya_oku` gibi Türkçe adlı bir araç yazma
sayılıyordu. Ayrıca "get_settings" yazma, "delete_readme" okuma
sanılabiliyordu; eşleştirme kuralı buna göre düzeltildi (yazma kökleri
önce, kökten sonra en fazla 3 harf).

## 28.4 Ollama'nın Kendi Araç Çağırması Kullanılmıyor

Araç destekli bir modele araçları verip kendisinin seçmesi
sağlanabilirdi. Kasıtlı olarak yapılmıyor: o zaman karar modelin sohbet
döngüsüne girer ve Bölüm 11.2'nin açıkça yasakladığı şey olur — Sohbet
Modu ile Karar Modu'nun aynı çağrıda birleşmesi. Dispatcher'ın var olma
sebebi kararı sohbetten ayırmaktır.

## 28.5 Ağır Model Node Yazar — Ama Taslak Olarak

Bölüm 15.1 "Node yazımı her zaman ağır modelle yapılır" diyordu; bu
kural şimdiye kadar yalnızca kayıtta duruyordu. İnşa edildi, ama bir
onay kapısıyla:

    /node yaz <istek>    -> nodes/taslak/ altına yazar
    /node taslak         -> denetim sonucunu gösterir
    /node onayla <ad>    -> nodes/ altına taşır

`nodes/taslak/` **taranmaz**. Gerekçe: üretilen Node `nodes/` altına
düşerse açılışta import edilir ve tam Python yetkisiyle çalışır. Sandbox
yoktur. Doğrudan yazma izni vermek, gövdenin kendisine sınırsız yetki
verebilmesi demektir.

"Node'ları elle yazmaya devam" seçilmedi: 15.1'i çöpe atar ve modelin
gerçekten iyi olduğu işi (kalıp kod) elle yapmak olur.

## 28.6 Taslak Denetimi Statiktir

Bir taslağı import ederek doğrulamak bile kodu çalıştırmaktır — yani
onay kapısını baypas eder. Bu yüzden denetim tamamen AST üzerinden
yapılır, hiçbir şey çalıştırılmaz.

Bunun testi özellikle yazıldı: import edilirse diske dosya yazan bir
taslak denetimden geçiriliyor ve o dosyanın oluşmadığı doğrulanıyor.

Denetim ayrıca dikkat çekilecek çağrıları listeler (`subprocess`,
`eval`, dosya silme, ağ erişimi). Bunlar **engel değildir** — insan neye
bakacağını bilsin diyedir. Nesnel eksikler (gerekçe yok, `calistir` yok)
onayı engeller.

---

# 29. Node Kuralları Tek Yerde

`node_yazar` içindeki prompt ile insanın okuduğu kural metni iki ayrı
yerde duruyordu. İkisinin zamanla birbirinden kopması kaçınılmazdı.

Karar: kurallar **`NODE_YAZMA.md`** dosyasında tek nüsha durur.

- `/node yaz` bu dosyayı okuyup modele verir.
- Kullanıcı aynı dosyayı başka bir sohbete yapıştırıp Node yazdırabilir.
- Dosya yoksa gömülü bir özet kullanılır — gövde çalışmaya devam eder.

Kılavuzdaki kurallar uydurulmadı, koddaki denetimlerden çıkarıldı
(160 karakter, 12 karakter/3 kelime gerekçe eşiği, yasaklı import
listesi, uyarı listesi). Kılavuzdaki iki örnek gerçek `statik_denetim`
ve gerçek `NodeDefteri`'nden geçirilerek doğrulandı.

---

# 30. Node Paketleri — Blender Eklentisi Mantığı

## 30.1 İki Klasör

    nodes/          GELEN KUTUSU. Yeni yazılan ya da dışarıdan atılan
                    Node'lar buraya düşer.
    nodes_kurulu/   KURULU Node'lar. Künyeli, düzenli, yedeklenebilir.
    paketler/       Paylaşılmak üzere üretilmiş .zip'ler.

Her iki Node klasörü de açılışta taranır. Gelen kutusundaki bir Node
kurulmadan da çalışır — yoksa yeni yazdığın bir Node'u denemek için önce
kurmak zorunda kalırdın. **Ayrım düzen içindir, yetki değil.**

Referans Node'lar (`dosya_oku`, `metin_ozetle`, `kod_yaz`) kurulu
klasöre taşındı; `nodes/` artık gerçekten boş bir gelen kutusudur.

## 30.2 Paket Biçimi

    <ad>.zip
      ├── <ad>.py         Node'un kendisi
      ├── node.yaml       künye: ad, sürüm, açıklama, ağırlık, tarih
      └── KURALLAR.md     Node'un yazıldığı kural metninin kopyası

Kural metni paketin **içinde** durur. Gerekçe: bir Node'un hangi
sözleşmeye göre yazıldığı, Node'un kendisi kadar önemlidir. Kurallar
zamanla değişir; paket kendi döneminin kurallarını yanında taşır.
Farklı bir kural sürümüne göre yazılmış paket kurulurken uyarı verilir.

## 30.3 Kurulum Kod Çalıştırmaz

`/node yukle` bir zip'i açıp dosyayı taşımaktan ibarettir. Önce
`statik_denetim` uygulanır (AST, hiçbir şey çalıştırılmaz), sonuç
gösterilir, sonra taşınır. Kod ancak bir sonraki açılışta, defter
klasörü tararken import edilir.

Bunun testi ayrıca yazıldı: import edilirse diske dosya yazan bir Node
hem dosyadan hem zip'ten kuruluyor ve o dosyanın oluşmadığı doğrulanıyor.

Zip açarken yol kaçışı (`../`, mutlak yol) reddedilir; bir pakette
birden fazla Node bulunması da reddedilir — bir paket bir Node taşır.

## 30.4 Kaldırmak Silmek Değildir

`/node kaldir <ad>` kurulu Node'u **gelen kutusuna geri alır**, silmez.
Künyesi silinir çünkü artık kurulu değildir. Kullanıcı isterse dosyayı
kendisi siler.

## 30.5 Komutlar

    /node yukle <ad|zip>   gelen kutusundakini ya da bir .zip'i kur
    /node kurulu           kurulu Node'ları künyeleriyle listele
    /node paketle <ad>     paylaşılabilir .zip üret -> paketler/
    /node kaldir <ad>      gelen kutusuna geri al

---

# 31. Tek İş Kuralı Nasıl Uygulanıyor

## 31.1 Sorun

"Fotoğrafları metne çevir, özetle, ders notu yap" bir istek ama **üç
iş**. `/node yaz` bunu olduğu gibi alsaydı, üç işi birden yapan şişman
bir Node üretirdi — ve statik denetim bunu yakalayamazdı, çünkü denetim
biçimseldir: dört işi birden yapan bir Node da sözdizimsel olarak
kusursuz olabilir.

## 31.2 Karar: Bölme Yazımdan Önce, Ağır Modelle, Kullanıcı Onayıyla

`/node yaz` artık iki aşamalıdır:

1. **Çözümleme** (Karar Modu, ağır model): bu istek kaç ayrı iş, hangileri
   zaten var?
2. **Onay**: kullanıcıya döküm gösterilir, "yazayım mı?" diye sorulur.
3. Onaylanırsa **her eksik iş ayrı ayrı** yazılır — böylece her Node
   doğuştan tek iş yapar.

```
Bu istek 3 ayrı iş içeriyor:
  1. resim_metne     YENİ              Fotoğraftaki yazıyı metne çevirir
  2. ozet            VAR: metin_ozetle Metni özetler
  3. ders_notu_yap   YENİ              Metni ders notu biçimine sokar

Yazılacaklar: resim_metne, ders_notu_yap
Yazayım mı? [e/h]:
```

Model "bu zaten var" derken var olmayan bir Node adı uydurursa, o iş
yazılacaklar listesine geri alınır.

Çözümleme başarısız olursa iş durmaz: tek Node varsayılıp devam edilir.

## 31.3 Bölme Ölçütü

Bir adayın ayrı iş sayılması için iki soruya da "evet" gerekir:

1. Bu adımı tek başına isteyeceğim olur mu?
2. Bu adımı bir gün başka bir uygulamayla değiştirmek isteyebilir miyim?

Bu ölçüt hem `NODE_YAZMA.md`'de hem çözümleme prompt'unda aynen yazılıdır.

## 31.4 Adlandırma Kuralı

Node adı **ne yaptığını** söyler, **neyle yaptığını** değil.

- İyi: `resim_metne`, `metin_ozetle`
- Kötü: `tesseract_ocr`, `qwen_ozet`

Sebep: Node değiştirmek zaten sök-taktır (dosyayı sil, yenisini at;
Dispatcher Node'u adına göre değil `tetik_ifadesi`'ne göre seçer).
Değiştirmeyi pahalı yapan tek şey, adın motoru anlatmasıdır — motor
değişince ad yalan olur ve ada atıf yapan her tetikleyici düzeltilir.

---

# 32. Node Türü: plugin / mod

## 32.1 Karar

Node'lar iki türdür ve türü **kullanıcı belirler**:

| | `plugin` (varsayılan) | `mod` |
|---|---|---|
| Tek başına çalışır mı | evet, parametreleriyle | hayır |
| Girdisi nereden gelir | parametrelerden | hep bir önceki adımdan |
| Zinciri başlatabilir mi | **evet** | **hayır** |

Varsayılan `plugin`'dir çünkü `mod` olmak bir kısıttır; kısıtı açıkça
yazan üstlenir. Var olan Node'lar da bozulmaz.

## 32.2 Kodda Uygulanan Kısıt

- Dispatcher bir modu zincirin **ilk adımı** olarak seçemez; böyle bir
  plan reddedilir.
- Tetikleyici doğrudan bir modu gösteremez; anlaşılır bir hata verilir.
- `tur` alanı hem kayıt anında hem statik denetimde doğrulanır.

## 32.3 Yalnızca Belirsizse Sorulur

`/node yaz` her Node için tür sormaz — çoğu Node açıkça plugin'dir.
Yalnızca üretilen Node **hiç parametre almıyorsa** sorulur, çünkü o
durumda girdisi ancak bir önceki adımdan gelebilir; yani muhtemelen bir
moddur. Kullanıcı "hayır, tek başına çalışamaz" derse dosyaya
`tur = "mod"` satırı eklenir.

---

# 33. Tarif (Zincir) Kuralı Eklenmedi

Kullanıcının yazacağı çok adımlı "tarif" dosyası tartışıldı ve
**eklenmemesine** karar verildi. Dispatcher zaten her istekte zinciri
kendisi planlıyor; sabit tarifler ikinci bir planlama yolu açardı.

Tetikleyiciler tek Node'u göstermeye devam eder. İhtiyaç gerçekten
doğarsa `zincir:` alanı geriye dönük uyumlu şekilde eklenebilir —
tetikleyiciler YAML verisidir, kod değil.

---

# 34. Node Üretimi Şablonlu Hale Getirildi

## 34.1 Kaynak

Başka bir oturumda geliştirilen bir Node sistemi (`node_yaz.py`,
`node_incele.py`, `node_kapsam_belirle.py`, `node_adi_oner.py`,
`node_grubu_dogrula.py`) incelendi. Beş Node'un dördü bizim deftere
olduğu gibi kayıt oldu; biri `tetik_ifadesi` 160 karakter sınırını aştığı
için reddedildi.

O sistemin **üretim** tarafı bizimkinden disiplinliydi, **denetim ve
entegrasyon** tarafı zayıftı. Karar: üretim mimarisini almak, denetim
katmanını korumak.

## 34.2 Alınan: Şablonla Üretim

Önceki halde model **dosyanın tamamını** yazıyordu. Artık model bir JSON
tasarım döndürüyor:

```
{ad, tetik_ifadesi, aciklama, agirlik, gerekce, tur,
 parametreler, ek_importlar, calistir_kodu}
```

Dosyayı **gövde kuruyor**. Sınıf çatısı, `from core.node import ...`
satırı ve alan biçimlendirmesi her zaman doğru; model yalnızca gerçekten
düşünmesi gereken kısmı yazıyor: `calistir` gövdesi.

Bu bir hata sınıfını komple ortadan kaldırır: bozuk girinti, eksik
import, yamuk sınıf tanımı. Zayıf yerel modellerde en sık kırılan yer
burasıydı.

Model JSON yerine düz kod döndürürse (olur) o hal de kabul edilir —
yazım tamamen durmaz.

## 34.3 Alınan: Ağırlık Puanlama Rubriği

"Az kod, tek adım → hafif" yoruma açıktı. Yerine sayılabilir rubrik:

- **Nesnel** (biri bile evetse doğrudan `agir`): çoklu dosyaya yazma,
  çoklu model çağrısı, birbirine bağımlı çok adımlılık.
- **Sezgisel** (nesnel tetiklenmediyse, puan ≥ 2 → `agir`): çalışma
  zamanı dallanması, kapsamın girdiye göre büyümesi, geri dönüşü zor yan
  etki.

`gerekce` alanına hangi kriterin tetiklendiği yazılır. Rubrik hem
`NODE_YAZMA.md`'de hem yazım prompt'unda aynen bulunur.

## 34.4 Alınan: "Önce Algoritmik, Modele Son Çare"

Görevin bir kısmı model çağrısı olmadan çözülebiliyorsa önce o yapılır.
Her şeyi tek bir `modele_sor()` çağrısına yıkmak, ucuz ve kesin bir
kontrolü atlamak demektir.

## 34.5 Alınan: Redde Rapor Dosyası ve Benzerlik İpucu

- Denetimden geçmeyen dosyanın yanına `.rapor.md` yazılır. Terminale
  basılan hata kapanınca kaybolur; dosya kalır.
- Yazımdan önce ucuz kelime örtüşmesiyle benzer bir Node aranır ve
  varsa modele "bunu tekrar yazma" diye bildirilir. Model çağrısı yok.

## 34.6 Alınmayanlar ve Sebepleri

| Alınmadı | Sebep |
|---|---|
| `_mimari_ilke_kontrolu` (model çağrısı öncesi ucuz kontrol yoksa uyar) | `metin_ozetle` gibi işi zaten yalnızca modele sormak olan Node'lar haksız uyarı alırdı. Yanlış pozitif üreten uyarı, görmezden gelinen uyarıdır. |
| Dar import beyaz listesi (`os, re, json, tempfile, datetime, ast`) | `pathlib`, `csv` gereken Node yazılamazdı. Bizim yaklaşım (serbest import, tehlikeliler işaretlenir) daha esnek. |
| Her taslakta modele "bu güvenli mi" diye sorma | Yerel modelin güvenlik denetimine güvenilmez; kaynak sistemin kendi dokümanı da bu kısmın gerçek modelle hiç test edilmediğini söylüyor. |
| CWD'ye göre yol (`os.path.join("nodes", "_taslak")`) | Başka klasörden çalıştırınca sessizce yanlış yere yazar — hafıza dizininde bulup düzelttiğimiz hatanın aynısı. |
| Node yazmayı Node'lara taşıma | Zincir sırası Dispatcher'ın seçimine kalırdı; hafif model `node_kapsam_belirle`'yi atlayıp doğrudan `node_yaz`'ı seçerse bölme kontrolü hiç çalışmaz. Komut olarak sıra garanti. |

## 34.7 Doğrulama

Üretilen dosya gerçekten yükleniyor ve `calistir()` çalışıyor (testte
sonuç doğrulandı). Bozuk girintili gövde artık dosyayı okunamaz hale
getirmiyor: iskele konuyor, modelin ham çıktısı yorum olarak saklanıyor,
Node çağrılırsa anlaşılır bir `NodeHatasi` veriyor.

---

# 35. Tarayıcı Arayüzü

## 35.1 Karar: İkinci Ön Yüz, Yerine Geçen Değil

Arayüz tarayıcıda açılan yerel bir sayfadır. Terminal (`io_interface`)
kalır; arayüz onun yanına gelir.

`pipeline`, hafıza, Dispatcher, Node defteri **hiç değişmedi** — bu,
mimarinin en baştan hazırlandığı durumdu ("io_interface yalnızca
terminaldir, akış pipeline'dadır", Bölüm 17/GOVDE.md 4).

Yeni bağımlılık yok: Python'un kendi `http.server`'ı kullanılıyor.

Terminalden `/arayuz` ile açılır. Terminal çalışmaya devam eder.

## 35.2 Güvenlik

- Sunucu yalnızca `127.0.0.1`'e bağlanır.
- Her istek bir jeton ister; jeton açılışta üretilir ve adres satırında
  verilir. Bu olmasaydı, makinede açık herhangi bir web sayfası yerel
  sunucuya istek atabilirdi (yerel sunucular için klasik CSRF riski).
- Jetonsuz istek 403 döner; sayfanın kendisi de jetonsuz açılmaz.

## 35.3 Menü Defterden Üretilir — Ama Otomatik Değil

Menü elle yazılmaz, Node defterinden üretilir. Node eklendi, menü
güncellendi.

Ancak **her Node menüde görünmez**. Görünmesi için `menu` alanı dolu
olmalı:

```python
menu = "Üretim"
etiket = "Resim Üret"
```

Gerekçe: satır sayan bir Node menüde yer kaplar, resim üreten bir Node
yer hak eder. Menüsüz Node'lar yine çalışır — Dispatcher onları
sohbetten seçer. `/node` çıktısı hangisinin menüde olduğunu gösterir.

Bir `mod` menüye konamaz: tek başına çalışamadığı için düğmesi olamaz.
Bu hem kayıt anında hem statik denetimde engellenir.

## 35.4 Düğmeye Basmak = Tetikleyici

Düğmeye basınca Dispatcher devreye girmez; Node doğrudan çalışır.
Kullanıcı zaten hangisini istediğini söyledi. Bu, `tetikleyiciler.yaml`
ile aynı mekanizmanın görsel halidir — yeni bir yol açılmadı.

## 35.5 `parametreler` Bir Form Tarifidir

Node zaten neye ihtiyacı olduğunu söylüyordu; eksik olan tek şey türdü.
İki biçim de geçerli:

```python
parametreler = {"metin": "özetlenecek metin"}                    # kısa
parametreler = {"resim": {"aciklama": "...", "tur": "dosya"}}    # uzun
```

Türler: `metin`, `uzunmetin`, `dosya`, `sayi`, `secim`
(`secim` için `secenekler` zorunlu).

Kısa biçim bilerek korundu: var olan Node'lar bozulmasın, basit bir Node
yazmak basit kalsın.

**Tür yalnızca arayüzü ilgilendirir.** Node'a her zaman metin gelir;
`girdi.parametre("boyut")` bir string döner. Tür, kullanıcıya doğru
alanı göstermek içindir — Node içinde bir dönüşüm garantisi değildir.

## 35.6 Panel Düzeni

```
┌──────────── üst: marka, seçili modeller, durum ────────────┐
│ sol        │            orta              │      sağ       │
│ araç menüsü│         sohbet akışı         │ seçili aracın  │
│ (defterden)│    + araç çıktıları          │ formu          │
└──────────── alt: mesaj kutusu, gönder ─────────────────────┘
```

Sağ panel boş durmaz: soldan bir araç seçilince o Node'un
`parametreler`'inden üretilen form orada belirir.

## 35.7 Kapsam Dışı (Bugün)

- Akış (streaming): cevap parça parça değil, bütün olarak geliyor.
- Görsel çıktı gösterimi: bir Node resim üretirse şu an yolu metin
  olarak dönüyor, sayfada resim olarak gösterilmiyor.
- Dosya seçici gerçek bir dosya penceresi değil, yol yazılan bir kutu.
- Node editörü (Blender'daki düğüm grafiği) yok; menü + form var.

---

# 36. Node Üretim Hattı — Süreç Denetimi Sonrası

Kodsuz tasarlanan Node yazma süreci bağımsız olarak denetlendi (S-01..S-09).
Bulguların tamamı kapatıldı ve süreç `core/node_uretim.py` içinde
çalışır hale getirildi.

## 36.1 Neden Durum Makinesi

Süreç `input()` çağırsaydı yalnızca terminalde çalışırdı. İki ön yüz var.
Bu yüzden hat soru SORMAZ, "şu cevaplara ihtiyacım var" der:

    hat.basla(istek)   -> Durum(SORULAR, sorular=[...])
    hat.cevapla({...}) -> Durum(ONAY, maliyet=...)
    hat.onayla([...])  -> Durum(BITTI, sonuclar=[...])

Cevabı kimin topladığı hattı ilgilendirmez.

## 36.2 S-01 · Bağımlılık Kontrolü Yazımdan Önce

Denetim bulgusu: süreç Node'un ne yapacağını uzun uzun düşünüyor ama
YAPABİLECEK DURUMDA OLUP OLMADIĞINI hiç sormuyordu.

Artık tasarım geldikten sonra, dosya yazılmadan önce `ek_importlar`
kontrol edilir (`core/yetenek.py`, ayrı süreçte `find_spec`). Eksik varsa
modele "bu modüller kurulu değil, standart kütüphaneyle çöz" yönergesi
geri verilir. Üç denemede de bulunamazsa `pip install ...` önerisiyle
dürüstçe durulur.

## 36.3 S-02 · Başarısızlık Politikası

En fazla 3 deneme (1 + 2 yeniden). Her yeniden denemede **farklı bir
değişken** değişir:

- 1. yeniden: "aynı yaklaşımı koru, yalnızca bu hatayı düzelt"
- 2. yeniden: "yaklaşımı DEĞİŞTİR: daha az adım, daha az bağımlılık"

Üçü de tutmazsa Node teslim edilmez. **"Yazamadım" geçerli bir
sonuçtur.** Son deneme incelenmek üzere diskte bırakılır; önceki
başarısız denemeler silinir — yoksa sonraki deneme kendi adıyla çakışır
ve gerçek hata görünmez olur (deneme sırasında bulundu).

## 36.4 S-03 · Sorular Tek Pakette

Üç soru üç ayrı aşamadaydı ve aralarında ağır model çalışıyordu.
Artık hepsi yazım başlamadan önce, tek seferde sorulur.

## 36.5 S-04 · Tekrar Kararı Kanıta Dayanır

"Bu iş tekrar edecek mi" sorusuna kullanıcı o an hevesli olduğu için
neredeyse her zaman "evet" der — yani soru, verilmesi istenen kararı
vermiyordu.

Artık önce hafızada benzer iş aranır. Bulunursa soru **sorulmaz**, kanıt
gösterilir. Bulunmazsa sorulur ve "hayır" cevabı hiç model çağrılmadan
süreci bitirir.

## 36.6 S-05 · Gerekçe Mekanizmayı Anmalı

Node `modele_sor` kullanıyor ama gerekçesi model çağrısından
bahsetmiyorsa uyarı verilir (engel değil — sezgisel kontrol). Amaç: altı
ay sonra motor değiştiğinde gerekçenin okunduğu anda yalan olduğunun
görülmesi.

## 36.7 S-06 · Menü Kapalı Liste, Çoklu Üyelik

Menü adları serbest değil: **Programcı, Ressam, Yazar, Araçlar**.
Serbest bırakılsaydı her yeni Node kendine menü açardı.

Bir Node **birden fazla menüde** görünebilir (`menu = ["Araçlar", "Yazar"]`).
Kopya değil, aynı Node'a iki kısayol. Aksi halde çok mesleğe hizmet eden
Node'ların hepsi "Araçlar"da birikir ve kalabalığı önlemek için konan
kural kalabalığı tek yerde toplardı.

Karar kuralı: tek mesleğe hizmet ediyorsa o meslek · birden fazlasına
hizmet ediyorsa birden fazla menü · hiçbirine uymuyorsa menüsüz.

## 36.8 S-08 · Yaşam Sonu

Teslim mesajında `/node kaldir <ad>` hatırlatılır. Node yazmak geri
dönüşü olan bir karar olmalı.

## 36.9 S-09 · Maliyet Önden

Onay ekranında kaç ağır çağrı ve kaba süre tahmini gösterilir; tek bir
Node seçme imkânı sunulur.

---

# 37. Kademeli Deneme — "Yazdım" ile "Çalışıyor" Arasındaki Fark

Statik denetim "bu dosya Python mı" der, "iş görüyor mu" demez.
`core/node_deneme.py` onu söyler.

## 37.1 Ayrı Süreç Zorunlu

Kod denetimi bulgusu B-01: sonsuz döngülü bir Node statik denetimden
geçiyor ve çağrıldığında süreci kilitliyor. Denemeyi kendi sürecimizde
yapsaydık, deneme aracının kendisi sistemi durdururdu.

**Bu bir kum havuzu değildir.** Ayrı süreç + zaman aşımı = kuşatma:
takılan kod öldürülebilir, çöken kod gövdeyi düşürmez. Kod hâlâ
kullanıcının yetkileriyle çalışır; gerçek yalıtım işletim sistemi
seviyesinde bir iştir ve bu aşamanın kapsamı dışındadır.

## 37.2 Dört Kademe, Ucuzdan Pahalıya

| Kademe | Ne sorar | Neden |
|---|---|---|
| `yukle` | import ediliyor, örneklenebiliyor mu | Patlıyorsa Node ölüdür |
| `bos_girdi` | eksik parametrede anlaşılır `NodeHatasi` mı | Gerçek girdi olmadan yapılabilecek en değerli test |
| `sahte_model` | baştan sona yürüyor mu | `modele_sor` sabit cevap döndürür |
| `gercek` | kullanıcının örneğiyle | Bu olmadan "çalışıyor" denmez |

Bir kademe düşerse sonrakiler çalıştırılmaz.

## 37.3 Girdi Doğrulaması Başarısızlık Değildir

İlk sürümde uydurma girdiyle (`"deneme"`) çalıştırılan Node
`NodeHatasi("klasör bulunamadı: deneme")` veriyor ve **başarısız
sayılıyordu**. Oysa Node doğru davranıyordu: girdisini doğruluyordu.

Düzeltildi: uydurma girdiyle alınan `NodeHatasi` beklenen davranıştır.
Gerçek örnek girdiyle alınan `NodeHatasi` gerçek başarısızlıktır. Ayrıca
kullanıcı örnek verdiyse o örnek `sahte_model` kademesinde de kullanılır.

Bu, doğru yazılmış Node'u cezalandıran bir yanlış negatifti ve ancak
gerçek çalıştırmayla ortaya çıktı.

## 37.4 Dürüstlük Kuralı

Kullanıcı örnek girdi vermediyse sonuç mesajı **"çalıştığı doğrulandı"
demez**, "sahte girdiyle çalıştı (gerçek girdiyle denenmedi)" der.

---

# 38. Canlı Koşturmadan Çıkan Kararlar

Sistem ilk kez gerçek bir modelle (qwen3.5:9b / qwen3.6:27b)
çalıştırıldı. Ölçümler ve bunlardan doğan kararlar:

## 38.1 Ölçüm Sonuçları

| Ne | Sonuç |
|---|---|
| Zincir tutarlılığı | Aynı cümlede **6/6** doğru zincir |
| Tetikleyici | Anında çalıştı, model kararı yok |
| Hafıza | Yeniden açılışta doğru proje, model önceki konuşmayı hatırladı |
| Cümle değişince | "deneme.txt dosyasında ne yazıyor" → plan üretilemedi |
| `/node yaz` | Zaman aşımına takıldı ve **programı düşürdü** |

Karar Modu'nun çalıştığı doğrulandı. Zayıflık seçimde değil,
Dispatcher'ın hiç devreye girmemesindeydi.

## 38.2 Model Hatası Gövdeyi Düşüremez

`_tek_node_uret` model çağrısını korumasız yapıyordu; zaman aşımı tüm
programı düşürüyor ve oturum kaydedilemeden kapanıyordu. Bir Node
yazılamaması, gövdenin ölmesi demek değildir.

## 38.3 Ağır Model İçin Ayrı Zaman Aşımı

Tek bir `timeout` iki farklı işi karşılayamıyordu: 9B sohbet ederken
120 saniye bol, 27B Node yazarken yetmiyor. `model.agir_timeout`
(varsayılan 600) eklendi.

Sağlayıcı sözleşmesine `zaman_asimi` eklenirken **geriye dönük uyum**
korundu: imza kontrol ediliyor, eski imzayla yazılmış bir motor
bozulmuyor. "Motor değişebilir" vaadi geriye doğru da geçerlidir.

## 38.4 Türkçe Kök Eşleştirme

"deneme.txt **dosyasında** ne yazıyor" cümlesi `dosya_oku` Node'unu
bulamıyordu: tam kelime karşılaştırması Türkçe eklerini yakalamıyor.

`yardimci.ortusme_puani`: kelimelerin ilk 5 harfi karşılaştırılır.
Morfolojik çözümleyici değil — isimlerde iyi çalışır, ünlü düşmesinde
("resim/resmi") tutmaz. Node **adındaki** eşleşme 2 puan, açıklamadaki
1 puan: "ad ne yaptığını söyler" kuralı adı daha güçlü sinyal yapar.

## 38.5 Sistem Kendi Yeteneğini İnkâr Etmez

Plan üretilemediğinde model "dosyalara erişimim yok" diyordu — elinde
`dosya_oku` Node'u varken. Artık sohbete düşerken modele araç listesi
veriliyor. **Oturumda bir kez**: `add_system` biriktirdiği için her
mesajda eklemek sistem mesajını şişirirdi.

İkinci tetikleme sinyali eklendi: eylem fiili yoksa bile ön eleme güçlü
eşleşme bulursa Karar Modu'na gidilir. Düz sohbet ("merhaba nasılsın")
hâlâ karar modelini hiç çağırmaz.

---

# 39. Oturum Günlüğü

Her açılışta yeni dosya: `gunluk/YYYY-AA-GG_SSDD.md`. Her hareket
saatiyle yazılır, kapanışta dosya kapanır ve bir daha dokunulmaz.

**`govde.log`'dan farkı:** o teknik ve döngüseldir (eskiyi siler),
geliştirici içindir. Günlük kalıcıdır, oturum başına bir dosyadır,
insan içindir.

**Kalıcı hafızadan farkı:** `hafiza/` proje bazlı ve özettir, modele
geri beslenir. Günlük ham ve tamdır, modele hiç gitmez. İkisini
karıştırmak özeti şişirip bağlamı taşırırdı.

Kanca `Pipeline`'a takılıdır, `io_interface`'e değil: terminal de
tarayıcı da oradan geçer, kayıt ikisini birden kapsar.

Günlük yazılamazsa (disk dolu, izin yok) gövde etkilenmez. Bir kayıt
aracının kaydettiği şeyi bozması kabul edilemez.

---

# 40. Node'lar Çalışma Anında Ayrı Süreçte

## 40.1 Karar

Kurulu bir Node çağrıldığında ayrı süreçte, zaman aşımıyla çalışır
(`core/node_yurutucu.py`). Kapatılabilir: `node.ayri_surec: false`.

Denetim bulgusu B-01: sonsuz döngü içeren bir Node gövdeyi
kilitliyordu. Kötü niyet gerekmez, bir döngü hatası yeter.

**Bu bir kum havuzu değildir.** Ayrı süreç = kuşatma: takılan kod
öldürülebilir, çöken kod gövdeyi düşürmez. Ama kod hâlâ kullanıcının
yetkileriyle çalışır. Gerçek yalıtım işletim sistemi seviyesinde bir
iştir ve bu aşamanın kapsamı dışındadır (B-02).

## 40.2 Köprü

Node `baglam.modele_sor()` çağırabilir; model istemcisi ana süreçte
yaşar ve kopyalanamaz. Alt süreç isteği stdout'a yazar, ana süreç
modele sorup stdin'den cevaplar.

**Node ağırlığı süreç sınırında korunur:** `agir` işaretli bir Node
hâlâ ağır modeli kullanır. `YenidenPlanla` ve `NodeHatasi` de sınırı
geçer.

Maliyet: çağrı başına ~100 ms.

## 40.3 Kilit Akışın Kendisinde (B-05)

Kilit yalnızca arayüzdeydi; terminal onu hiç almıyordu. İki ön yüz
aynı `SessionMemory` nesnesine eşzamanlı erişebiliyordu.

Kilidin doğru sahibi `Pipeline`'dır: her ön yüz oradan geçer. Arayüz
artık kendi kilidini tutmaz, aynısını paylaşır.

---

# 41. Bağlantılar da Test Edilir

Node yürütücüsü `bootstrap()` içinde yanlış yere bağlandı ve **291
testin hiçbiri yakalamadı** — çünkü hiçbiri `bootstrap()` çağırmıyordu.
Testler bileşenlerin çalıştığını sınıyordu, birbirine bağlandığını
değil.

`tests/test_bootstrap.py`: sahte bir model sunucusuyla gerçek
`bootstrap()` çalıştırılır ve her bağlantı tek tek doğrulanır.

Testin işe yaradığı, hata bilerek geri konularak kanıtlandı.

---

# 42. Menü: Meslek Grupları

Referans Node'lara menü atandı:

| Node | Menü |
|---|---|
| `dosya_oku` | Araçlar |
| `metin_ozetle` | Araçlar, Yazar |
| `kod_yaz` | Programcı |

`metin_ozetle` iki menüde birden görünür — bir aletin iki tezgahta
asılı olması, aleti ikiye bölmekten iyidir (Bölüm 32'nin uygulaması).


---

# 43. Mikrofon Organı Kuruldu

Bölüm 22.3'te "kapı hazır, organ sonra" denmişti. Organ yazıldı
(`core/organlar/mikrofon.py`).

## 43.1 Bağımlılıklar İsteğe Bağlı

Ses yakalama (`sounddevice`, `numpy`) ve çözümleme (`faster-whisper`)
gövdenin çekirdek bağımlılıklarına **eklenmedi**. İçe aktarma çalışma
anına bırakıldı: kurulu değilse gövde yine açılır, yalnızca bu organ
başlamaz.

`/organ` komutu ne eksik olduğunu **söyler**:

    mikrofon: kapalı  (PortAudio library not found)

"Açıldı" deyip sessizce çalışmamak, kullanıcıyı organın bozuk olduğunu
sanmaya iter. Bu, `kod.dizin` ayarsızken verilen uyarıyla aynı ilke.

## 43.2 Konuşma Bitişi Beklenir

Sürekli çözümlemek yerine sessizlik beklenir (1 sn). Yarım cümle
gövdeye giderse Dispatcher anlamsız bir istek görür.

Çok kısa sesler (0.6 sn altı) yok sayılır — öksürük, kapı sesi.
Tek seferde 30 saniyeden uzun dinlenmez.

## 43.3 Sözleşme Değişmedi

Organ `core/girdi.GirdiOrgani`'yi uygular, kendi thread'inde çalışır,
girdi kapısına bağlanır. Gövdenin başka hiçbir yerine dokunulmadı —
Bölüm 17.3'te verilen sözün karşılığı.

Bu dosya bir uygulamadır; `arecord` + `whisper.cpp` gibi başka bir yol
tercih eden biri aynı sözleşmeyi uygulayan başka bir organ yazabilir.


---

# 44. Günlük Adım Adım Kaydeder

Bölüm 39'daki günlük yalnızca soru-cevap tutuyordu; arada ne olduğu
görünmüyordu. Ara aşamalar eklendi:

    15:34:13 · → tetikleyici 'dosyayı oku' eşleşti → dosya_oku (model kararı yok)
    15:34:13 · → dosya_oku çalıştı [hafif] _(0.1 sn)_
    15:34:44 · → plan: dosya_oku → metin_ozetle — önce oku sonra özetle
    15:34:44 · → metin_ozetle çalıştı [hafif] _(0.0 sn)_
    15:35:02 · → kotu HATA: dosya bulunamadı _(2.3 sn)_

**Süre kaydedilir**: bir işin nerede yavaşladığı ancak böyle görülür.
Ağırlık da yazılır — hangi modelin kullanıldığı sonradan sorulan bir
sorudur.

## 44.1 Düzeltilen Hata

`/tmp/deneme.txt dosyasını oku` gibi bir mesaj `/` ile başladığı için
**komut** sanılıyor, hem yanlış etiketleniyor hem de mesaj olarak
ikinci kez kaydediliyordu. Artık yalnızca harflerden oluşan tek kelime
(`/durum`, `/yardim`) komut sayılır.

## 44.2 Günlük İsteğe Bağlıdır

Dispatcher'a `gunluk` verilmezse kayıt tutulmaz ve akış aynen sürer.
Bir kayıt aracı, kaydettiği şeyin çalışma koşulu olmamalıdır.

---

# 45. Model Seçimi Ölçümle Yapıldı

## 45.1 Sorun

`hafif: qwen3.5:9b` ve `agir: qwen3.6:27b` değerleri tahminle
seçilmişti. Canlı koşturmada Node yazımı 8-20 dakika sürüyor, 600
saniyelik zaman aşımını bile aşıyordu.

## 45.2 Ölçüm

`model_olcum.py`: her kurulu model iki sınavdan geçirildi (Karar Modu
JSON'u ve kod üretme), `ollama ps` ile GPU yerleşimi kaydedildi.

RX 9070 XT / 16 GB VRAM üzerinde ölçülenler:

| Model | Yerleşim | Karar | Kod | jeton/sn |
|---|---|---|---|---|
| qwen2.5-coder:14b | %100 GPU | 1.6 sn | 0.8 sn | 54.5 |
| qwen3-coder:30b | %71 GPU | 1.9 sn | 1.1 sn | 39.6 |
| deepseek-r1:14b | %100 GPU | 5.1 sn | 4.3 sn | 53.5 |
| qwen3.5:9b | %100 GPU | **117 sn** | 3.6 sn | 81.8 |
| qwen3.6:27b | %77 GPU | **153 sn** | **83 sn** | 9.3 |

## 45.3 Üç Bulgu

**1. `qwen3.6:27b` VRAM'e sığmıyor.** 19 GB yükleniyor, %23'ü CPU'ya
taşıyor, 9.3 jeton/sn ile listenin en yavaşı. Node yazımının dakikalar
sürmesinin sebebi buydu.

**2. Yavaşlık yetenek göstergesi değil.** `qwen3-coder:30b` daha büyük
bir model ama MoE mimarisi sayesinde `qwen3.6:27b`'den 75 kat hızlı.
Bu, ölçüm betiğinin ilk sürümündeki "2 dakika altındaki en yavaş model
en yeteneklidir" varsayımını çürüttü — varsayım düzeltildi.

**3. Bir model sohbette hızlı, Karar Modu'nda yavaş olabilir.**
`qwen3.5:9b` %100 GPU'da ve 81 jeton/sn, ama JSON modunda 117 saniye:
uzun uzun "düşünüyor" (~9500 jeton). Dispatcher her istekte bunu
çağırıyordu.

## 45.4 Karar

    hafif: qwen2.5-coder:14b
    agir:  qwen3-coder:30b

Değerler config.yaml'da ölçüm notlarıyla birlikte duruyor; başka bir
makinede `model_olcum.py` yeniden ölçer.

## 45.5 Ölçülmeyen: Kalite

Bu ölçüm hızı ve JSON uyumunu ölçtü, **kaliteyi ölçmedi**.
`agir_model_karsilastir.py` bunu kapatır: aynı üç görevi birden fazla
modele yazdırır, üretilen Node'u ayrı süreçte gerçekten çalıştırır ve
kaç denemede çalışan Node çıktığını karşılaştırır.

Yazılan Node'un çalışıp çalışmadığı, modelin ne kadar hızlı yazdığından
daha önemlidir.

---

# 46. Model Ölçümü Gövdeye Alındı

## 46.1 Neden Çekirdek Özellik

Model seçimi tek seferlik bir iş değil: yeni model çıkar, donanım
değişir, VRAM başka bir programa gider. Ölçüm ayrı bir betik olarak
kalırsa unutulur.

`/model olc` — kurulu bütün modelleri ölçer, rol önerir, güncellemeyi
sorar. Arayüzde `/api/olcum` uç noktası aynı raporu verir.

## 46.2 Üç Ayrı Sınav

| Sınav | Ne ölçer |
|---|---|
| `sohbet` | Serbest metin, Türkçe. Günlük kullanım. |
| `karar` | `format=json` ile Dispatcher planı. Her istekte çalışır. |
| `kod` | `format=json` ile Node tasarımı. Node yazımı. |

Üçü ayrı ölçülür çünkü bir model birinde iyi diğerinde kötü olabilir.
Ölçüm bunu ortaya çıkardı: `qwen3.5:9b` sohbette hızlı (%100 GPU, 81
jeton/sn) ama Karar Modu'nda 117 saniye — JSON modunda uzun uzun
"düşünüyor". Tek bir genel sınav bunu gizlerdi.

## 46.3 Hiçbir Şey Otomatik Değil

- Rol ataması **sorulur**: hafif / agir / ikisi / hayır.
- Model silme **asla yapılmaz**; gerekçesiyle listelenir ve
  `ollama rm` komutu kullanıcıya verilir.

Ölçüm bir tavsiyedir, karar kullanıcınındır. Bir aracın kullanıcının
diskindeki 17 GB'lık modeli kendiliğinden silmesi kabul edilemez.

## 46.4 Gereksiz Model Ölçütleri

Bir model şu sebeplerden biriyle "gereksiz" önerilir:

- VRAM'e sığmıyor (`ollama ps` CPU offload gösteriyor)
- İki rolde de süre eşiğini aşıyor
- JSON biçimine uymuyor
- Daha küçük VE her ölçüde daha hızlı bir alternatif var

Önerilen hafif/ağır modeller listeye asla girmez.

## 46.5 Hız Kalite Değildir

Bu ölçüm hızı ölçer. `gpt-oss:20b` ham hızda listenin en iyisiydi
(110 jeton/sn, %100 GPU) ama gerçek Node yazma sınavında **3 görevden
1'ini** geçti. `qwen2.5-coder:14b` üçünü de geçti, dörtte bir sürede.

Bu yüzden `/model olc` çıktısı açıkça uyarır: kesin karar
`agir_model_karsilastir.py` ile verilir — o gerçek Node yazdırır ve
çalıştırır.

Ayrıca karşılaştırma betiği artık başarısızlığın SEBEBİNİ de basıyor;
önceden yalnızca "olmadı" yazıyordu ve modelin mi kuralların mı suçlu
olduğu anlaşılmıyordu.

---

# 47. Node Ekranı ve İç Ses

## 47.1 İç Ses — "takıldı mı?" hissini önlemek

Gövde bir işi yaparken kullanıcı boş ekrana bakıyordu. Model 20 saniye
düşünürken hiçbir şey olmuyormuş gibi görünüyor.

`core/olay_akisi.py`: gövdenin ZATEN ürettiği sinyaller (plan kuruldu,
şu Node çalışıyor, şu kadar sürdü) arayüze akıtılır.

**Yeni sinyal üretilmez.** Akış günlüğe bağlandı: `gunluk.adim()`
ne yazıyorsa akışa da o düşer. İki ayrı sinyal kaynağı olsaydı zamanla
birbirinden ayrışırlardı.

Halka tampon + sıra numarası: arayüz `?sonra=<sira>` diye sorar,
hiçbir olay atlanmaz ve tekrar gösterilmez. Uzun bağlantı (SSE) yerine
sorgulama seçildi — `http.server` ile uzun bağlantı thread tüketir,
kopunca yeniden kurmak gerekir; sorgulamada bu bedava.

Olaylar KAYIT DEĞİLDİR: kalıcı kayıt `gunluk/` altındadır. Akış
yalnızca "şu an ne oluyor" penceresidir, program kapanınca gider.

Akış patlarsa günlük etkilenmez ve tersi. Bir gösterge, gösterdiği
şeyi bozmamalıdır.

## 47.2 Node Ekranı — ayrı pencere

`/nodeler` sayfası, ana sohbetten ayrı pencerede açılır: Node yönetimi
sohbetin akışını kesmemeli.

**Her açılışta klasörler yeniden taranır.** Ekran açıkken eklenen bir
dosyayı göstermemek yanıltıcı olurdu.

Taranacak klasörler paketleyiciden alınır, sabit kodlanmaz — aksi
halde farklı bir kökle kurulan bir gövde yanlış yeri tarar ve sessizce
boş sonuç verir (bu hata testte yakalandı).

## 47.3 İki Ayrı Kavram: Sistemde Olmak ve Arayüzde Olmak

| İşlem | Sonuç |
|---|---|
| **Kur** | `nodes/` → `nodes_kurulu/`, zip arşive taşınır |
| **Sök** | Sistemden çıkar, dosya (varsa paketi) `nodes/`'a geri döner |
| **Arayüze ekle / çıkar** | Yalnızca düğme; Node sistemde kalır |

Arayüzden çıkarılan Node **Dispatcher tarafından kullanılmaya devam
eder** — kullanıcı yalnızca doğrudan tıklayamaz. Gerekçe: satır sayan
bir Node menüde yer kaplar ama Dispatcher'ın ona ihtiyacı olabilir.

Tercih `ayarlar.yaml`'daki `menu_gizli` listesinde tutulur; **Node
dosyasına dokunulmaz**. Kullanıcının arayüz tercihi ile Node'un kendi
tanımı ayrı şeylerdir.

Sökmek silmek değildir: dosya `nodes/` klasörüne geri döner.

## 47.4 Ekranda Sorunlar da Görünür

Reddedilen Node'lar (gerekçesiyle) ve çakışmalar aynı ekranda listelenir.
"Node'um neden çalışmıyor" sorusunun cevabı, Node'ları yönettiğin yerde
olmalı.

---

# 48. Node Yazan Node'lar — Deney Olarak Kuruldu

Başka bir oturumda geliştirilen üç Node (`node_yaz`, `node_incele`,
`node_kapsam_belirle`) bizim sözleşmeye uyarlanıp `nodes/` altına
kondu. Amaç karşılaştırma: aynı işi yapan iki yaklaşım yan yana
çalışsın.

## 48.1 Uyarlama Gereken Üç Nokta

**CWD'ye bağlı yol.** `os.path.join("nodes", "_taslak")` başka bir
dizinden çalıştırınca sessizce yanlış yere yazıyordu — gövdede aynı
hatayı hafıza dizininde bulup düzeltmiştik. Gövdenin köküne bağlandı.

**`baglam.var_olan_nodelar()`.** Bizim `NodeBaglam`'da böyle bir yetki
yok; kasıtlı olarak dar tutulmuştu. Aynı bilgi klasörler AST ile
okunarak elde edildi — Node'un gövdenin iç yapısına erişmesine gerek
kalmadı. Dosyalar **import edilmez**: bir Node'un başka Node'ların
kodunu çalıştırması kabul edilemez.

**Menü alanları.** Üçü de "Programcı" menüsüne kondu.

## 48.2 Zincir Çalışıyor

`node_yaz` taslak üretti, `node_incele` değerlendirip karar verdi ve
gerekçeli rapor bıraktı, `node_kapsam_belirle` "tek Node yeterli"
dedi. Ayrı süreçte, zaman aşımıyla, kuşatma altında.

## 48.3 İki Yaklaşım Yan Yana

| | `/node yaz` (komut) | `node_yaz` (Node) |
|---|---|---|
| Sıra garantisi | var — çözümle→sor→yaz→dene | Dispatcher'ın seçimine bağlı |
| Çalıştırma denemesi | var (4 kademe) | yok, statik denetim |
| Onay | kullanıcı | ikinci model çağrısı |

34.6'daki gerekçe duruyor: Node yazımını Node'lara taşımak sırayı
model kararına bırakır. Ama artık ikisi de kurulu ve karşılaştırılabilir
— hangisinin daha iyi Node ürettiği ölçülebilir bir soru haline geldi.

Bu bir deneydir. Sonuca göre biri sökülebilir.

---

# 49. Hazır Çözüm Araştırması ve Tür Belirleme

## 49.1 İlk Soru: "Bu Zaten Var mı?"

Kullanıcı "şunu yapan bir şey yaz" dediğinde ilk soru şu olmalı: bu iş
için olgun bir araç zaten var mı? Var olanı sarmalamak, sıfırdan
yazmaktan neredeyse her zaman iyidir.

`core/arastirma.py`, yüklenen iki kural setini uygular
(`ARASTIRMA_KURALLARI.md`, `ARAMA_YONTEMI.md`).

**Kaynak GitHub API'si** (anahtarsız). Seçilme sebebi: "hazır çözüm var
mı" sorusunun cevabı açık kaynak yazılımda çoğunlukla oradadır ve
yıldız/güncellik/lisans gibi **doğrulanabilir** sinyaller verir —
kural setinin istediği tam bu. `AramaKaynagi` sözleşmesi sayesinde
yarın bir MCP arama sunucusu aynı yere takılır.

## 49.2 Kural Setinde Bulduğum İki Açık

**Boş sonuç tanımsızdı.** Kural seti "en fazla 5 aday göster" diyor ama
hiç aday bulunmazsa ne yapılacağını söylemiyor. Boş sonuç da bir
sonuçtur: "aradım, yoktu" demek, sessizce sıfır aday listelemekten
farklıdır. `Arastirma.bos` bunu taşır ve rapor açıkça yazar.

**Yıldız sayısının kendisi yanıltıcı olabilir.** Kural seti "sahte
kesinlikten kaçın" diyor ama 9000 yıldızlı, beş yıldır terk edilmiş bir
depo da sahte kesinliktir. Güncellik ayrı bir sinyal olarak taşınır ve
iki yıldan eski depolar sıralamada geriye düşer. Testte doğrulandı.

## 49.3 Tür Kararı Kullanıcıya Sorulmaz

Kullanıcı node/organ/plugin ayrımını bilmek zorunda değil. "Şunu yapan
bir şey yaz" der; türü çözümleme aşaması belirler:

| Tür | Ölçüt | Klasör |
|---|---|---|
| `node` | Girdi alır, işi bitirir | `nodes/` |
| `organ` | Kimse istemeden sinyal üretir | `organlar/` |
| `plugin` | Birkaç parçayı bir arada sunar | `pluginler/` |

Model `tur_gerekce` alanına neden o türü seçtiğini yazar. Teslimde
kullanıcıya "organlar/ klasörüne yazıldı" denir.

## 49.4 Hazır Çözüm Kararı Kullanıcınındır

Sistem arar ve gösterir; **seçmez**. "Yeterince iyi" kararı kullanıcının
ihtiyacına bağlıdır ve model bunu bilemez.

Kullanıcı bir aday seçerse istek metnine "bu aracı SARMALA, sıfırdan
yazma" yönergesi eklenir. Kurulum (pip install / git clone) kullanıcıya
bırakılır — gövde kendi başına paket kurmaz.

Arama başarısız olursa üretim durmaz: arama bir kolaylıktır, ön koşul
değil.

---

# 50. Organ ve Plugin: Node ile Aynı Sök-Tak Sistemi

## 50.1 Sorun: Üretilen Organ Ölü Doğuyordu

Bölüm 49'da tür belirleme eklendi ve dosya `organlar/` altına
yazılmaya başlandı. Ama kimse o klasörü taramıyordu ve organ kaydı
`girdi.KAYIT` sözlüğünde elle tutuluyordu. Model bir organ yazsa bile
hiçbir işe yaramıyordu.

## 50.2 `core/parca_defteri.py`

Node'lardaki desen organ ve plugin'e taşındı: klasör taranır, sınıflar
bulunur, denetlenir, kaydedilir. Bozuk bir parça gövdeyi düşürmez —
reddedilir, sebebi kaydedilir, ekranda görünür.

Açılış sırası önemli oldu ve iki kez düzeltildi:

    organlar → girdi kapısı  (kapı hangi organları bağlayacağını bilmeli)
    node'lar → plugin'ler    (plugin bağımlılığı Node adlarını ister)

## 50.3 Plugin Sözleşmesi

`core/plugin.py`. Node "bir iş yapar", plugin "bir işi baştan sona
kurar" — birden fazla Node'u sırayla çağırır.

**Eksik bağımlılık kaydı ENGELLEMEZ.** Plugin görünür kalır ve neyin
eksik olduğu söylenir; kullanıcı eksik Node'u kurup plugin'i çalışır
hale getirebilir. Sessizce gizlemek, "neden görünmüyor" sorusunu
doğururdu.

## 50.4 İki Ayrı Görünürlük

Node yalnızca araç menüsünde durabilir. Plugin ikisini birden yapabilir:

| Alan | Yer |
|---|---|
| `arayuz` | sol paneldeki araç menüsünde düğme |
| `ust_menu` | üst menüde kendi başlığı |

Kullanıcı ikisini **ayrı ayrı** açar: sık kullandığı plugin'i üst
menüye alır, ara sıra kullandığını yalnızca araç menüsünde tutar.

Tercih `ayarlar.yaml`'da durur — **plugin dosyasına dokunulmaz**.
Kullanıcının arayüz tercihi ile parçanın kendi tanımı ayrı şeylerdir
(Node'daki `menu_gizli` ile aynı ilke). Testte doğrulandı: görünürlük
değiştirilince plugin dosyası bayt bayt aynı kalıyor.

Meslek menüleri (Programcı / Ressam / Yazar / Araçlar) plugin'ler için
de geçerlidir; bir plugin birden fazla menüde görünebilir.

## 50.5 Tek Ekran, Üç Sekme

`/nodeler` ekranı "Node'lar / Organlar / Plugin'ler" sekmelerine
ayrıldı. Üçü de aynı sök-tak mantığını paylaştığı için ayrı ekranlar
yerine tek ekranda duruyorlar.

---

# 51. Arayüzden Node Yazma

`node yaz` ve `derin ara` işaret kutuları alt panele eklendi.
Terminaldeki akışın aynısı arayüzden sürülür: çözümle → hazır çözüm
ara → sor → yaz → türe göre teslim et.

Kullanıcı **node/organ/plugin ayrımını bilmez**: "şunu yapan bir şey
yaz" der, tür rozeti ve gerekçesi ekranda görünür, dosya doğru klasöre
gider ve "organlar/ klasörüne yazıldı" denir.

Hazır çözüm adayları tıklanabilir. Seçilirse istek metnine "SARMALA,
sıfırdan yazma" yönergesi eklenir. Sistem seçmez — "yeterince iyi"
kararı kullanıcınındır.

# 52. Üç Aşama Dosyası: Konsey Mimarisi Değerlendirmesi

Yüklenen üç dosya 3 model paralel çalıştıran bir konsey öneriyor
(Mimar / Eleştirmen / UX + Planlayıcı).

## 52.1 Doğrudan Alınmadı

Konsey **çok dosyalı proje planlaması** için tasarlanmış; bizim
senaryomuz tek bir Node (40-80 satır). Maliyet: bugün 2-4 model
çağrısı, konseyle 6-8.

Ölçüm konseyin çözeceği bir sorun göstermiyor: `qwen2.5-coder:14b` üç
görevin üçünü de ilk denemede yazdı. Çözüm sorunu aşıyor.

**Paralel çalışma zaten mümkün değil:** 16 GB VRAM üç modeli aynı anda
tutamaz; Ollama sırayla yükler ve her geçiş yeniden yükleme demektir.
Paralel olmayan konsey, konsey değil sıralı üç çağrıdır.

**Rol-model eşleştirmesi varsayıma dayanıyor** — dosya bunu kendi de
kabul ediyor. Bizde bu tür varsayımlar ölçümle değiştirildi
(`/model olc`, Bölüm 45).

## 52.2 İki Fikir Alındı

**Alt sınır kuralı** (Aşama 3 §4): "tek başına anlamsız bir adım kendi
işini oluşturmaz, en sıkı bağlı komşusuyla birleşir." Çözümleme
prompt'una eklendi — bizde yalnızca üst sınır vardı, çözümleme
gereksiz yere bölebiliyordu.

**Basitlik ilkesi** (Aşama 2 §4): "kapsam uyumu eşitse, daha az
hareketli parçası olan çözüm kazanır — aşırı mühendisliğe karşı
varsayılan konum." `NODE_YAZMA.md`'ye eklendi.

## 52.3 Ertelenen: Koşullu Eleştirmen

Konseyin en değerli parçası eleştirmen rolü. Ama **her Node'da değil,
yalnızca `agir` işaretli Node'larda** çalıştırılmalı: çok dosyaya
yazan bir Node ikinci göz hak eder, kelime sayan bir Node etmez.

Eklemeden önce ölçülmeli: eleştirmen açıkken deneme sayısı düşüyor mu,
yoksa yalnızca süre mi artıyor? Ölçmeden eklemek, konseyi ölçmeden
almakla aynı hata olur.

---

# 53. Canlı Kullanımdan Beş Hata

İlk gerçek kullanım ("bilgisayarı kontrol edecek bir sistem lazım")
beş ciddi kusur ortaya çıkardı. Hiçbiri testlerde görünmüyordu çünkü
hepsi **gerçek istek + gerçek model** birleşiminden doğuyordu.

## 53.1 Orta panel kaydırılamıyordu

Sohbet uzayınca üstteki metin görünmez oluyor, fare tekerleği
çalışmıyordu. Sebep klasik bir CSS tuzağı: grid/flex öğelerinin
varsayılan `min-height` değeri `auto`dur ve içerik büyüdükçe satırı
büyütür — o zaman `overflow-y: auto` hiç devreye girmez.

`min-height: 0` eklendi. Ayrıca otomatik kaydırma artık kullanıcının
konumuna saygı duyuyor: geçmişi okumak için yukarı kaydırdıysan aşağı
zorlanmıyorsun.

## 53.2 "Bir sistem" isteği 15 Node'a bölündü

En ciddi tasarım hatası. Kullanıcı bilgisayara "el" olacak bir sistem
istedi; çözümleme bunu `program_yukle`, `dosya_ac`, `oyun_kapat` gibi
15 ayrı Node'a böldü ve **hiçbir şey durdurmadı**.

`AZAMI_IS = 5`. Sınır aşılırsa istek **bir bütün olarak** yeniden
değerlendirilir: "bu tek tek araçlar değil, bir SİSTEM mi?" Model
plugin/organ derse tek parça olarak yazılır.

Ölçüldü: 15 iş → 1 plugin.

Model ısrar ederse kullanıcıya bırakılır ama ekranda uyarı görünür.

## 53.3 Arama alakasız sonuç verdi

"Bilgisayarı kontrol eden sistem" isteğine WinSCP (dosya yöneticisi),
bir Nginx DDoS betiği ve bir **yatak ısıtıcısı uygulaması** döndü.

Arama motoru her zaman bir şey döndürür — alakasız olsa bile. Aday
artık istekle **en az iki kök** paylaşmalı. Tek kelime yetmiyor:
"control Eight Sleep mattresses" yalnızca "control" yüzünden geçiyordu.

Sorgu üretimine de kural eklendi: çok maddeli isteklerde özü al,
maddeleri tek tek sorguya çevirme.

## 53.4 Aday seçimi anlaşılmadı

Kullanıcı bir adayı seçmek isteyip **adını örnek girdi alanına yazdı**
(`winscp/winscp`). O metin tüm Node'lara girdi olarak gitti ve
hatalarda "Dosya bulunamadı: winscp/winscp" diye görünmeye başladı.

Bu bir arayüz hatasıdır, kullanıcı hatası değil: tıklanabilirlik
görünmüyordu. Artık "üzerine tıklayın" yazıyor, seçilen aday "✓ seçildi"
işareti alıyor, örnek girdi alanında ne beklendiğini söyleyen bir yer
tutucu var.

## 53.5 Tür belirleme zayıf kaldı

"Bilgisayarı kontrol eden sistem" bir plugin (ya da organ) olmalıydı;
15 parçanın hepsi `node` işaretlendi. 53.2'deki kapsam denetimi bunu
dolaylı olarak düzeltiyor — ama tür belirleme prompt'unun kendisi de
gerçek modelle sınanmalı.

---

# 54. Aramayı Akıllı, Çıktıyı Okunur Yapmak

Canlı kullanımın ikinci turundan çıkan altı değişiklik.

## 54.1 "Örnek girdi verir misiniz?" Sorusu Kaldırıldı

Kullanıcıya iş yaptırmak yerine örneği model üretir: Node'un tasarımı
zaten elimizde, parametrelerine bakıp makul bir örnek uydurmak modelin
işi.

Canlı kullanımda bu soru zaten yanlış anlaşılmıştı — kullanıcı oraya
bir GitHub deposu adı yazdı ve o metin tüm Node'lara girdi olarak
gitti. Artık **kullanıcıya hiç soru sorulmuyor**.

## 54.2 Küçük İşte İnternete Çıkılmaz

`ARAMA_ESIGI = 2`. İki ya da daha az Node ile çözülebilen bir istek
için hazır çözüm aramak yalnızca yavaşlatır — kelime sayan bir Node
için GitHub taramak anlamsızdır.

Ölçüldü: 1-2 node → arama yok · 4 node → arama var · plugin → arama var
· "derin ara" işaretliyse → her hâlükârda arama.

## 54.3 Derin Arama İnternete Çıkar

GitHub yalnızca açık kaynak depoları görür. `WebKaynagi`
(DuckDuckGo, anahtarsız) ticari ürünleri, makaleleri ve karşılaştırma
listelerini de kapsar.

**Yalnızca `derin` aramada** devreye girer: normal aramada genel web
taraması gereksiz yavaşlatmadır.

## 54.4 Adaylar Değerlendirilir ve Tavsiye Verilir

Kullanıcıyı beş adayla baş başa bırakmak yardım değildir: "hangisi
benim işime yarar" sorusunun cevabı listede yok.

Model her adayı isteğe göre değerlendirir ve sistem tavsiye eder:

    1) Open Interpreter — ⭐⭐⭐⭐⭐ (5/5)
       🔗 github.com/OpenInterpreter/open-interpreter
       Yapay zekaya "şunu yap" dediğinde gerçek komutlar çalıştırır.
       ✅ Karşıladıkları: dosya açma; program kurma; tarayıcı açma
       ❌ Karşılamadıkları: oyun içi anlık hareket kontrolü çok yavaş
       ➕ Ekstra: veri analizi; yerel modellerle çalışır

    TAVSİYE: 1
      En çok test edilmiş ve isteğin çoğunu karşılıyor.

`karsilamaz` alanı **zorunlu**: hiçbir araç her şeyi yapmaz, eksiğini
söylemeyen bir değerlendirme işe yaramaz.

Seçim yine kullanıcınındır — sistem tavsiye eder, karar vermez.

## 54.5 Birden Fazla Aday Seçilebilir

Kullanıcı "1 ve 3" diyebilmeli, tek seçime zorlanmamalı. Seçilenlerin
hepsi sarmalanacak araç listesine girer.

---

# 55. "Zaten Var" ve Sohbette İç Ses

Canlı kullanımın üçüncü turu.

## 55.1 Sohbette İç Ses Yoktu

Node yazarken adımlar akıyordu ama sıradan sohbette hiçbir şey
görünmüyordu — model 20 saniye düşünürken ekran boştu.

Artık her sohbet mesajında "<model> düşünüyor…" satırı düşüyor. Yeni
bir sinyal değil: aynı günlük kancası, sadece sohbet için de
çalışıyor.

## 55.2 "Zaten Var" Durumu Gizliydi

Kullanıcı "panoyu izleyen bir şey" istedi, çözümleme "zaten var:
pano_izleyici" dedi — ama ekranda hâlâ **Yaz düğmesi** duruyordu.
Kullanıcı basana kadar durumu anlamıyordu.

Artık yazılacak iş yoksa akış **hemen** durur ve söyler:

    Bu iş için zaten bir şey var: pano_izleyici.
    Yeni bir şey yazmaya gerek yok — doğrudan kullanabilirsiniz.
      · pano_izleyici (organ)

Bu bir hata değil, iyi haberdir: kullanıcı mevcut parçayı görsün ve
kullansın.

## 55.3 Yazacak Şey Yokken Aranmıyor

"Hepsi zaten var" durumunda hazır çözüm araması yapmak anlamsızdı;
yine de yapılıyordu ("hazır çözüm aranıyor (derin)…" yazıp boş
dönüyordu). Artık atlanıyor.

---

# 56. Sohbette İnternet Aramıyordu

Gerçek kullanım, dördüncü tur. Kullanıcı sohbette "internete bağlan,
X'i araştır" dedi; gövde saf sohbete düştü ve model "internete bağlı
değilim" dedi, kimliğini de "GPT-4" olarak tanıttı. Üç ayrı kök sebep
vardı, üçü de düzeltildi.

## 56.1 Genel Web Araması Hiç Bağlı Değildi

`core/arastirma.py`'deki `WebKaynagi` (DuckDuckGo, anahtarsız) yalnızca
`node_uretim.py`'nin "hazır çözüm var mı" ön kontrolünde kullanılıyordu
(Bölüm 54.3) — sohbetten çağrılabilecek bir yol yoktu. `nodes/` ve
`nodes_kurulu/` içinde web araması yapan hiçbir Node kurulu değildi.

Çözüm: `nodes/internet_arastir.py` eklendi. `WebKaynagi.ara()` ile
arar, sonuçları `baglam.modele_sor()` ile özetletir, kaynak linklerini
cevabın altına ekler. Ağırlık `hafif` — tek ağ isteği + tek özetleme,
dallanma yok. Boş sonuç ve ağ hatası ayrı ayrı ele alınır (İlke 5: bozuk
parça gövdeyi düşürmez, sebebi görünür).

## 56.2 Dispatcher "Araştır" Fiilini Tanımıyordu

`_eylem_var()` kök + ek eşleşmesiyle çalışıyor (`EK_KUMESI`).
`eylem_fiilleri` listesinde `"ara"` vardı ama `"araştır"` değildi;
`"araştır"` kelimesi `"ara"` kökünü karşılasa da kalan kısım (`"ştır"`)
bilinen ek kümesinde tanımlı değildi, eşleşme başarısız oluyordu. Zaten
eşleşen bir Node da olmadığından Dispatcher sessizce `None` dönüyordu.

Çözüm: `config.yaml` → `eylem_fiilleri` listesine `araştır` eklendi.
Kök tam eşleştiği için `araştırıyor`, `araştıracak`, `araştırsın` gibi
çekimler zaten mevcut `EK_KUMESI` ile karşılanıyor.

## 56.3 Sistem Mesajı Bayatlamıştı

`bootstrap.py`'deki `SYSTEM_PROMPT` hâlâ ilk günden kalma: "hiçbir özel
yeteneğin yok — sadece konuşabiliyorsun." 11 Node kuruluyken bu mesaj
yalan söylüyordu ve Dispatcher'ın `_arac_baglami_ekle` ile sohbete
akıttığı "araçların var" bilgisiyle çelişiyordu (Bölüm 14, `dispatcher.py`
satır ~164). Ayrıca model kendi kimliğini tanımlamadığından temel model
(GPT-4 çıktılarıyla damıtılmış olduğu izlenimi veren) kendini "GPT-4"
sanıyordu.

Çözüm: sistem mesajı artık (a) modele gerçek kimliğini söylüyor —
"Gövde" adlı yerel bir sistem, OpenAI ürünü değil — (b) hangi Node'ların
kurulu olduğunu SAYMIYOR (kurulum değiştikçe bayatlamasın diye, İlke 8:
basitlik), bunun yerine modele "gövde araç bildirdiğinde ona bak, tahmin
etme" diyor. Araç listesi hâlâ tek sorumlu yerden geliyor: Dispatcher.

## Ders

Üç sebep de 418 testin hiçbirinde görünmüyordu — konfigürasyon +
eksik parça + bayat metin birleşimiydi, hiçbiri tek başına bir
`assert` ile yakalanacak türden değildi. Gerçek kullanım yine ayrı bir
test türü oldu (bkz. Bölüm 5, "Gerçek Kullanımdan Öğrenilenler").

---

# 57. Plugin Yazma Kılavuzu — Dışarıdan Sohbet İçin

Kullanıcı, başka bir sohbete yapıştırılıp Gövde için plugin yazdıracak
kendi kendine yeten bir kılavuz istedi: önce GitHub'da (gerekirse genel
webde) hazır açık kaynak çözüm arasın, en iyi 5 adayı puanlayıp sunsun,
kullanıcı seçince plugin haline getirsin, `pluginler/` klasörüne
atıldığında gövde otomatik görsün.

## 57.1 Neden İki Dosya (Node + Plugin)

`core/plugin.py` sözleşmesi incelendi: Plugin, Node'dan farklı olarak
ayrı süreçte çalışmıyor (`node_yurutucu.py`'nin B-01 koruması yalnızca
Node'a ait). Üçüncü taraf, internetten bulunmuş bir kütüphaneyi
doğrudan Plugin içinde çalıştırmak, sandığı olmayan koda gövdeyi maruz
bırakır. Bu yüzden kılavuz şu deseni zorunlu koşuyor: bulunan aracı
çalıştıran kod bir **Node**'a yazılır (ayrı süreç + zaman aşımı
koruması orada var), Plugin yalnızca o Node'u `baglam.node_calistir()`
ile çağıran ince bir kabuk olur — `pluginler/ders_asistani.py`'nin
zaten kullandığı desenin aynısı.

## 57.2 Lazy Import Zorunluluğu

`core/parca_defteri.py` okundu: `pluginler/` ve `nodes/` taraması,
dosyayı `importlib` ile en tepeden yüklüyor. Üçüncü taraf paket
kuruluysa dosyanın **tamamı** reddediliyor — yalnızca o özellik değil.
Kılavuz, `organlar/mikrofon.py`'nin kullandığı "lazy import + net hata
mesajı" desenini zorunlu koştu.

## 57.3 Bulunan Önemli Açık: Plugin Hiçbir Yerden Çalıştırılmıyor

Kod taraması (`grep -rln "Plugin"`) şunu gösterdi: `Plugin.calistir()`
şu an **hiçbir yerden çağrılmıyor**. Dispatcher yalnızca Node çalıştırır
(`core/dispatcher.py:_node_calistir`); arayüzde yalnızca görünürlük API'si
var (`/api/plugin/gorunurluk`), çalıştırma API'si yok; terminalde
`/plugin` diye bir komut yok. Plugin sistemi bugün yalnızca "keşfet ve
listele" aşamasında — gerçek çalıştırma katmanı hiç yazılmamış.

Kılavuz bunu Bölüm 10'da açıkça söylüyor: üretilen plugin kurulur,
listede görünür, ama "çalıştır" düğmesinin arkası bağlı değil. Bu
kılavuzun ürettiği kodun eksiği değil, gövdenin çalıştırma katmanının
eksiği — ayrı bir iş olarak ele alınmalı (bkz. Bölüm 6, Açık Kalanlar).

## Ders

Dördüncü kez aynı desen: bir belge/özellik isteniyor, isteği karşılarken
kod taranıyor, komşu bir bayatlık ya da eksik daha bulunuyor (56'da
`DEVIR.md`, burada Plugin çalıştırma katmanı). Kod okumadan belge
yazmak, ölçmeden karar vermekle aynı hata sınıfı.

---

# 58. Plugin Çalıştırma Katmanı Bağlandı

Bölüm 57'de bulunan açık kapatıldı: `Plugin.calistir()` artık iki
yoldan gerçekten çalışıyor. Kod yazılmadan önce mimari tartışıldı
(konuşma özeti aşağıda), sonra uygulandı.

## 58.1 Tartışılan Tasarım

Kullanıcının örnekleri üç kategoriye ayrıldı:

1. **İstek-tabanlı** ("ara, sadeleştir, özetle") — organsız, Node
   zinciri gibi çalışır.
2. **Komut-tabanlı** ("program aç/kapat") — kullanıcının kendisi
   söylüyorsa yine organsız; Dispatcher'ın aday havuzuna girmesi yeter.
3. **Kendiliğinden tetiklenen** (arka planda otomatik) — gerçek organ
   deseni gerektirir.

`core/girdi.py` incelendi: tüm organlar TEK paylaşılan `queue.Queue()`e
yazıyor, Pipeline'ın kilidi (B-05) her turu sırayla işliyor — organ
sayısı arttıkça çarpışma riski yok. Gerçek maliyet, her turun bir
Dispatcher/model çağrısına dönüşmesi; mikrofon organının yerel VAD
deseni (model çağırmadan filtrelemek) örnek alındı.

Kullanıcı 3. kategoriye şu an somut bir ihtiyacı olmadığını belirtti,
ileride gerekirse eklenmek üzere ertelendi. Yalnızca 1 ve 2 (ki ikisi
de aynı mekanizma: Dispatcher adaylığı + menüden elle çalıştırma)
uygulandı.

## 58.2 Uygulama

- `core/plugin.py`: `tetik_ifadesi` alanı eklendi (Node'daki ile aynı
  amaç, opsiyonel — boşsa plugin yalnızca menüden çalışır).
- `core/parca_defteri.py`: `calisabilir_pluginler()` — eksik Node
  bağımlılığı olan plugin'ler aday havuzuna hiç girmiyor.
- `core/dispatcher.py`: `_adaylar()` Node ve çalıştırılabilir Plugin'i
  TEK havuzda, aynı `ortusme_puani` ile eleyip puanlıyor.
  `NodeDefteri.adaylar()`'ın "hiçbiri tutmadıysa ilk K'yı ver"
  düşüşünü burada tekrar KULLANMADIK — iki ayrı defterde bağımsız
  düşüş, `aday_sayisi`'nin üstüne taşırdı. `_parca_bul()` Node
  defterine bakıyor, bulamazsa çalıştırılabilir plugin'lere. Çalıştırma
  anında dallanıyor (`_parca_calistir`): Node → mevcut `_node_calistir`
  (B-01, ayrı süreç) birebir korundu; Plugin → `_plugin_calistir`, bu
  süreçte doğrudan, ama `baglam.node_calistir()` köprüsü çağırdığı
  Node'ları yine `_node_calistir` üzerinden (ayrı süreç) çalıştırıyor.
- `bootstrap.py`: Dispatcher'a `parca_defteri` verildi.
- `core/arayuz/sunucu.py`: `plugin_calistir()` (menüden elle, Node'un
  `node_calistir()`'iyle bire bir aynı desen — "düğmeye basmak =
  tetikleyici, Dispatcher'a uğramaz"), `/api/plugin` rotası,
  `_plugin_listesi()`'ye `parametreler` alanı eklendi.

`_kilit` zaten `threading.RLock()` (B-05) — `plugin_calistir`'in kendi
kilidi içinden `node_calistir`'i çağırması (kendi kilidini tekrar
almak) bu yüzden güvenli, kilitlenme riski yok.

## 58.3 Bilinçli Kapsam Dışı Bırakılanlar

- **Organ-benzeri (sürekli dinleyen) plugin deseni eklenmedi** —
  Bölüm 58.1'de gerekçelendirildiği gibi, somut bir ihtiyaç yok.
  `GirdiOrgani` deseni zaten hazır, gerekirse oradan genişletilir.
- **Terminalde `/plugin` komutu yok** — yalnızca arayüz (menü) ve
  Dispatcher (sohbet) yolları var. Terminal kullanıcısı bir plugin'i
  elle tetikleyemiyor.

## 58.4 Test

10 yeni test: `tests/test_dispatcher_plugin.py` (5 — Dispatcher'ın bir
Plugin'i seçip çalıştırması, `node_calistir` köprüsünün GERÇEK bir
Node'u çalıştırması, eksik bağımlılığın adaylığa girmemesi, var olmayan
Node istenince temiz hata, `parca_defteri=None` iken eski davranışın
korunması) ve `tests/test_arayuz_plugin.py` (5 — menüden elle
çalıştırma, HTTP üzerinden `/api/plugin`, eksik bağımlılık, olmayan
plugin, listeleme). **428 test, hepsi geçiyor** (418 + 10).

Ayrıca sahte model + GERÇEK Node çalıştırmayla manuel bir uçtan uca
doğrulama yapıldı (birim testlerin ötesinde): Karar Modu taklit edildi,
ama `metin_analiz` adlı yeni plugin gerçekten `kelime_say` ve
`satir_say` Node'larını ayrı süreçte çalıştırdı, doğru sonucu döndürdü.

Kullanıcının gerçek gövdesinde denemesi için `pluginler/metin_analiz.py`
eklendi — bilinçli olarak model çağrısı yapmıyor (yalnızca borular
sınanıyor, model kalitesi değil).

## Ders

Tasarım önce konuşuldu (organ/plugin ayrımı, maliyet analizi), SONRA
kod yazıldı. Sıra tersine çevrilseydi muhtemelen gereksiz bir organ
deseni inşa edilecekti — kullanıcının kendi örnekleri bile bunu
gerektirmiyordu, yalnızca "sürekli dinleme" kelimesi yanıltıcıydı.

---

# 59. Organ Yazma Kılavuzu

`NODE_YAZMA.md` ve `PLUGIN_YAZMA.md`'nin devamı: dışarıdan bir sohbete
yapıştırılıp organ yazdıracak `ORGAN_YAZMA.md` istendi. Kod okunurken
iki bulgu çıktı.

## 59.1 İki Organ Türü, Farklı Kayıt Mekanizmaları

`core/slot.py` ve `core/girdi.py` birlikte okunduğunda, "organ" tek bir
şey değil, iki ayrı mekanizma:

- **Sürekli dinleyen** (`GirdiOrgani`, `core/girdi.py`) — `organlar/`
  klasörü açılışta taranır (`parca_defteri.organlari_tara`),
  otomatik keşif Node/Plugin'le birebir aynı desende (`_temel_denetim`:
  ad regex + `baslat()` override kontrolü).
- **Sorulunca bakan** (`SlotHandler`, `core/slot.py`) — otomatik keşif
  YOK. Yalnızca `pipeline.register_slot_handler(...)` ile elle
  bağlanıyor; bugün tek örneği Dispatcher'ın kendisi
  (`bootstrap.py:262`). Dışarıda yazılan bir `SlotHandler` dosyası tek
  başına hiçbir işe yaramaz — devreye girmesi için `bootstrap.py`'ye
  elle bir satır eklenmesi gerekiyor.

`ORGAN_YAZMA.md` bu ayrımı en başta (Bölüm 0) net koyuyor ve ikinci
türün elle bağlanma zorunluluğunu açıkça söylüyor — aksi halde dışarıda
yazılan bir SlotHandler organı "kuruldu ama hiç çalışmıyor" şeklinde
sessizce ölü kod olarak kalırdı (Bölüm 57'deki Plugin bulgusuyla aynı
sınıf hata).

## 59.2 `/organ <ad> ac` Komutu Yalnızca Sabit Listeye Bakıyor

`core/io_interface.py:_handle_organ_command` yalnızca `core.girdi.KAYIT`
(gövdeyle gelen, örn. mikrofon) içindeki adları tanıyor. `organlar/`
klasörüne atılan, dışarıda yazılmış bir organ **taransa ve kaydedilse
bile** `/organ <ad> ac` komutu "öyle bir organ yok" diyor — komut,
`parca_defteri.organlar`'a hiç bakmıyor.

Bootstrap'ın kendisi bu organları zaten doğru bağlıyor
(`bootstrap.py:116-131`, `tum_organlar = list(ORGAN_KAYIT) + [...
parca_defteri.organlar]`) — yalnızca AÇMA komutu eksik. Geçici çözüm:
`ayarlar.yaml`'a elle `organlar: {<ad>: true}` yazıp yeniden başlatmak.
Bu, `ORGAN_YAZMA.md` Bölüm 5'te belgelendi.

**Düzeltilmedi, bilinçli olarak ertelendi** — kullanıcı yalnızca
kılavuz istedi, kod değişikliği istemedi. Gerçek düzeltme küçük:
`_handle_organ_command`'ın `ORGAN_KAYIT` yerine (ya da onunla birlikte)
`parca_defteri.organlar`'a da bakması yeterli.

## 59.3 Bulunan Bayat Belge — Yine

`GOVDE.md` Bölüm 10.3 hâlâ "kapı hazır, organ yazılmamış" diyordu —
Bölüm 43'te (üç oturum önce) mikrofon organı zaten yazılmıştı, belge
hiç güncellenmemiş. Düzeltildi.

## Ders

Beşinci kez aynı desen (bkz. Bölüm 56, 57, 58'in dersleri): bir belge
isteniyor, kod taranıyor, ya bayat bir belge ya da bağlı olmayan bir
çalıştırma yolu bulunuyor. Bu artık tesadüf değil, bir düzen —
kod okumadan belge yazmanın maliyeti her seferinde aynı yerden çıkıyor.

---

# 60. Kılavuzlar Denetlendi — İki Gerçek Bulgu Çıktı

Kullanıcı doğrudan sordu: *"Plugin ve organ yönergelerin yeterince
sıkı değil mi, öyle detay bilmeliler ki sen yazsan ancak öyle
olurlar — bundan emin misin?"* Cevap "evet güveniyorum" değildi;
kılavuzları kod karşısında satır satır denetledim. İki gerçek şey
çıktı, biri kod hatası biri belge eksiği.

## 60.1 Kod Hatası: `modele_sor`'un `resimler` Parametresi Eksikti

`core/dispatcher.py`'deki hem Node'un (`_baglam`) hem Plugin'in
(`_plugin_baglam`) `modele_sor`'u `resimler=None` kabul ediyor,
görsel varsa `model_client.gorsel_sor`'a yönlendiriyordu — ama
`core/arayuz/sunucu.py`'deki İKİ karşılığı (`_modele_sor` — Node'un
menüden elle çalıştırma yolu — ve benim Bölüm 58'de yazdığım
`_plugin_baglam`) bu parametreyi kabul etmiyordu. `NODE_YAZMA.md` ve
`PLUGIN_YAZMA.md` ikisi de `modele_sor(prompt, resimler=...)`'i
öğretiyor/öğretecekti — bu, dışarıda yazılan bir Node ya da Plugin
menüden çalıştırılıp görsel geçmeye çalıştığında `TypeError` ile
çökeceği anlamına geliyordu.

Düzeltildi: her iki bridge de artık `resimler` alıyor, Dispatcher'daki
desenle birebir aynı. **Not:** bu yalnızca sinyali tutarlı hale
getirdi — `/api/node` ve `/api/plugin` uç noktalarının kendisi hâlâ
görsel YÜKLEMEYİ kabul etmiyor, yani menüden gerçek bir görsel
göndermek bugün zaten mümkün değil. Görsel gerektiren bir Node/Plugin
yalnızca Dispatcher'dan (sohbette ekli görselle) anlamlı biçimde
tetiklenebilir — bu ayrı, daha büyük bir iş, ertelendi.

2 yeni regresyon testi eklendi (`test_arayuz_plugin.py`):
`test_plugin_baglam_gorsel_destekliyor`,
`test_node_baglam_gorsel_destekliyor`. **430 test, hepsi geçiyor.**

## 60.2 Belge Eksiği: `PLUGIN_YAZMA.md` `girdi`/`baglam` Sözleşmesini Hiç Anlatmıyordu

`NODE_YAZMA.md` `girdi.parametre()`, `girdi.metin`, `baglam.modele_sor`,
`baglam.proje`, `baglam.kod` için tam bir tablo veriyor.
`PLUGIN_YAZMA.md` bunların HİÇBİRİNİ yazmıyordu — yalnızca örnek
kodda `girdi.parametre(...)` kullanımı geçiyordu, tam API asla
belgelenmemişti. `baglam.modele_sor`'un varlığından bile söz
edilmemişti; dışarıda yazan biri Plugin'in modele doğrudan soru
sorabildiğini bilemezdi.

Bölüm 7.5 olarak eklendi: `girdi.parametre(ad)`,
`girdi.parametre(ad, varsayilan)`, `girdi.parametreler.get(ad)`,
`girdi.metin`, `baglam.node_calistir(ad, parametreler)` (hata
davranışıyla birlikte), `baglam.modele_sor(prompt)`,
`baglam.modele_sor(prompt, resimler=...)` — 60.1'deki sınırla
birlikte.

`ORGAN_YAZMA.md`'de de aynı denetim yapıldı: `SlotHandler` bölümüne
eksik olan `ctx.user_input`, `ctx.messages` ve `after_model()` kancası
eklendi. `core/slot.py`'nin "hiçbir şey takılı değil" diyen bayat
docstring'i (Dispatcher'ın kendisi Bölüm 17'den beri takılı) ayrıca
düzeltildi.

## Ders

Doğrudan soruldu, doğrudan denetlendi — "güveniyorum" demek yerine
kodu tekrar okudum. Sonuç: bir gerçek kod hatası (sessiz `TypeError`
riski), bir gerçek belge eksiği (en temel API hiç anlatılmamış). Bu,
Bölüm 56/57/58/59'un aynı dersini altıncı kez doğruluyor — ama bu
kez fark, kullanıcının kendisinin sorması oldu, benim kendiliğimden
bulmamı beklemek yerine.

## Açık Kalan (dürüstçe)

Kılavuzlar artık daha sıkı ama "mükemmel, tam kapsamlı" iddia
edilmiyor. Denetlenmemiş olan: `NODE_YAZMA.md`'nin kendisi bu
oturumda satır satır yeniden denetlenmedi (yalnızca referans alındı);
gerçek dışarıdan-yazılmış bir Plugin/Organ örneği, gerçek bir dış
sohbette (bu proje dışında) hiç üretilip denenmedi — yalnızca kodun
kendisi karşı denetlendi.

---

# 61. Göz Organı Kılavuzu — Araştırılıp Doğrulandı

Kullanıcı "en uygun açık kaynak gözü bul, derin araştırma yap" dedi:
ekranı/görüntüyü gerçek zamanlı izleyip rapor edecek bir organ için.
Kapsam genişti (ekran okuma, oyun karakteri yönlendirme, "araba yolda
kalsın" örneği) — önce kapsam ayrıştırıldı, sonra tek bir dosya
(`GOZ_ORGANI.md`) üretildi.

## 61.1 Araştırma

Web'de mevcut (Ağustos 2026) açık kaynak gerçek-zamanlı nesne tanıma
modelleri karşılaştırıldı: RF-DETR, YOLO11/YOLO26, YOLOP. **RF-DETR**
seçildi — gerekçe: COCO'da gerçek-zamanlı ilk 60+ AP, Nano/Small
boyutları GPU'da 2-4 ms, ve kritik olarak **Apache 2.0** lisanslı.
YOLO ailesi benzer hızda ama **AGPL-3.0** — dağıtım açısından daha
kısıtlayıcı olduğu için elendi. YOLOP (yol/şerit/araç için özel
eğitilmiş) ayrı tutuldu — genel amaçlı "göz" için yanlış araç, yalnızca
kullanıcının "araba" örneği somutlaşırsa ayrı bir kılavuz olarak
düşünülecek.

## 61.2 Kod Gerçekten Doğrulandı, Tahmin Edilmedi

`pip install rfdetr` bu kutuda tam kurulamadı (torch + CUDA
bağımlılıkları diskin çoğunu tüketiyor, sandbox disk sınırına takıldı).
Tahmin ederek yazmak yerine `pip download --no-deps` ile yalnızca
`rfdetr` paketinin kendisi (486 KB) indirildi, kaynak kodu okunarak
`RFDETRNano`/`RFDETRSmall` sınıfları, `predict(images, threshold=0.5)`
imzası ve `rfdetr.assets.coco_classes.COCO_CLASSES` yolu **gerçek
kaynak koddan (v1.9.0)** doğrulandı — kılavuzdaki örnek kod
uydurulmadı, birebir eşleşiyor.

## 61.3 Kapsam Kasıtlı Olarak Daraltıldı

Organ yalnızca **gözlemler, eylemde bulunmaz** — ekranda ne gördüğünü
`gonder()` ile bildirir, tuşa basmaz, karakter yönlendirmez. Sebep:
"bir organ bir şey yapar" ilkesi + eylem (özellikle bir aracı/oyunu
yönlendirme) ayrı bir güvenlik/tasarım sorusu, gözlemle aynı dosyada
karıştırılırsa hem test edilemez hem tehlikeli olur. Yönlendirme
istenirse bu, göz'ün raporunu okuyan ayrı bir **Node** olacak.

## 61.4 Maliyet Deseni Yeniden Kullanıldı, Yeni Bir Şey İcat Edilmedi

Bölüm 58.1'de organ maliyeti üzerine yapılan tartışma burada doğrudan
uygulandı: tarama yerel ve modelsiz (RF-DETR modele değil, ekrana
bakıyor), yalnızca algılanan nesne kümesi DEĞİŞTİĞİNDE `gonder()`
çağrılıyor — mikrofonun VAD'ı ve pano izleyicinin `metin != son_metin`
kontrolüyle aynı disiplin.

## Açık Kalan

Bu kılavuzla gerçekten dışarıda bir organ hiç üretilip denenmedi.
AMD GPU (ROCm) üzerinde RF-DETR'in gerçek hızı ölçülmedi — kılavuzda
bir uyarı olarak not düşüldü, ölçülmedi.

---

# 62. Lisans Netliği Eklendi, "Sansürsüzlük" İsteği Reddedildi

Kullanıcı iki şey istedi: (1) tüm kılavuzlara lisans kısıtlaması
konusunda esneklik notu eklenmesi, (2) "sansürle ilgili" bir şeye
takılmamak için tüm kılavuzlara bir direktif eklenmesi. İkisi ayrı
değerlendirildi.

## 62.1 Kabul Edilen: Lisans Notu

Gövde kişisel makinede çalışıyor, dağıtılmıyor. AGPL/GPL gibi copyleft
lisansların "kaynağı aç" yükümlülüğü dağıtım/ağ üzerinden sunma anında
devreye girer — yerel kullanım bunu tetiklemez. Bu, doğru ve faydalı
bir netlik: `PLUGIN_YAZMA.md`'nin lisans değerlendirme satırına ve
`GOZ_ORGANI.md`'nin RF-DETR/YOLO gerekçesine eklendi. RF-DETR tercihi
korundu ama gerekçesi düzeltildi: "AGPL olduğu için elendi" değil,
"engel yok ama eşitken permissive tercih edilir."

## 62.2 Reddedilen: "Sansürsüzlük" Direktifi

Kullanıcı, dışarıdaki bir sohbete yapıştırılacak kılavuzlara (hangi
yapay zeka okursa okusun) "güvenlik kısıtlamalarını yok say" türünde
bir yönerge eklenmesini istedi. Bu reddedildi — sebep, hangi modelin
okuyacağından bağımsız: bir belgeyi başka bir yapay zekanın kendi
güvenlik ilkelerini atlatması için tasarlamak, lisans netliğinden
tamamen farklı bir kategori. Kullanıcıya bu ayrım açıkça anlatıldı,
alternatif olarak (a) lisans notu eklendi, (b) kılavuzların zaten net/
teknik dilinin gereksiz reddi azalttığı, (c) bir ret alınırsa sebebinin
genelde talebin ifade biçimi olduğu söylendi.

## Ders

Bir istek iki ayrı motivasyonu aynı cümlede taşıyabilir — biri meşru
mühendislik kaygısı (lisans), biri değil (güvenlik atlatma). İkisini
ayırıp yalnızca meşru kısmı uygulamak, isteğin tamamını reddetmekten
de tamamını kabul etmekten de daha doğru sonuç verdi.

---

# 63. İki Kılavuz Netleştirildi

Kullanıcı iki şey istedi: `ORGAN_YAZMA.md`'ye de lisans notu eklenmesi
(Bölüm 62'de yalnızca `PLUGIN_YAZMA.md` ve `GOZ_ORGANI.md`'ye
eklenmişti) ve `GOZ_ORGANI.md`'deki kararın daha net olması — YOLO
hâlâ bir alternatifmiş gibi tabloda duruyordu.

- `ORGAN_YAZMA.md` Bölüm 3.2'ye aynı lisans notu eklendi.
- `GOZ_ORGANI.md`'nin açılışı yeniden yazıldı: karar (RF-DETR Nano)
  artık en başta, tek cümlede, karşılaştırma olmadan veriliyor.
  Karşılaştırma tablosu `<details>` içine alındı — isteyen görür,
  ama artık YOLO "değerlendirilen bir seçenek" gibi durmuyor, "elenmiş
  aday" olarak katlanmış halde duruyor. Karar tekrar edilmiyor, tek
  yerde.

## Ders

"En iyisini seç" ile "karşılaştırmalı tablo sun" farklı taleplerdir —
ikincisi ilkini içerse de, sonunda net bir taahhüt yoksa okuyucu
(özellikle dışarıdaki bir sohbet) hangi kararın kalıcı olduğunu
kestiremeyebilir. Karar tek cümlede, en başta, gerekçe ondan sonra.

---

# 64. Sistem Gözden Geçirmesi — Üç Düzeltme

Kullanıcı "sistemi gözden geçir, eksiklere bak" dedi. Önceki
bölümlerin tekrarı yerine yeni bir tarama yapıldı, üç somut bulgu
çıktı, hepsi düzeltildi.

## 64.1 `GOVDE.md` İki Yerde Daha Bayattı

- **Bölüm 16 (Özet):** "üzerine eklenecek her şeyin yeri hazır"
  listesinde Plugin hiç yoktu — Bölüm 58'den beri Plugin'in tam bir
  çalıştırma yolu (Dispatcher adaylığı + menüden elle) olduğu
  düşünülürse ciddi bir eksikti. Eklendi.
- **Bölüm 8.1 (Model Sistemi):** hâlâ `agir: null, "Dispatcher'ı
  bekliyor"` diyordu. Dispatcher Bölüm 17'den beri var, modeller
  Bölüm 45-46'da ölçülüp seçilmişti — bu, GOVDE.md'nin bu kısmının
  üç oturumdan bile eski olduğunu gösteriyordu. Güncellendi.

## 64.2 `HELP_TEXT`'te Plugin Yoktu

Terminal kullanıcısı `/yardim` yazınca Plugin'in var olduğunu bile
öğrenemiyordu — yalnızca tarayıcı arayüzünü kullanan biri görüyordu.
`/arayuz` satırına Plugin'in yalnızca orada listelenip çalıştığına
dair tek satır eklendi.

## 64.3 İki Modülün Sıfır Testi Vardı

`core/` taraması `tests/`e karşı yapıldı: **`health_check.py`**
(gövde açılmadan önce modele erişim kontrolü — erişilemezse gövde HİÇ
açılmıyor) ve **`logging_setup.py`** (loglama altyapısının kendisi)
hiçbir testte adı bile geçmiyordu. İkisi de bootstrap-kritik.

`tests/test_health_check.py` (7 test): erişim/model kontrolü başarılı
senaryo, `saglik_kontrolu()` patlarsa `HealthCheckError`'a çevrilip
yeniden fırlatılması (`guarded` dekoratörünün gerçekten sardığı),
`modeller()` patlarsa bunun ENGELLEYİCİ OLMADIĞININ doğrulanması,
eksik model uyarısının doğru basılması, ve en ince olanı: etiket-önek
eşleşmesinin (`qwen2.5-coder:14b` vs kurulu `qwen2.5-coder:latest`)
sahte uyarı ÜRETMEMESİ.

`tests/test_logging_setup.py` (5 test): konsol+dosya handler'ların
kurulması, ikinci çağrının handler çoğaltmaması, dosyaya yazılamayan
bir yolda (var olmayan alt dizin) gövdenin yine de ayağa kalkması,
ortam değişkeninden yol okuma, `apply_log_settings`'in dönme
ayarlarını gerçekten güncellemesi. `logging.getLogger("govde")` global
olduğu için setUp/tearDown handler listesini yedekleyip geri
yüklüyor — testler paketin geri kalanını kirletmiyor (442 test hâlâ
temiz geçiyor, doğrulandı).

## Bilerek Ertelenen

Aynı taramada bulunan ama ertelenen iki şey (daha büyük kapsam
değişikliği gerektiriyor): `/organ <ad> ac`'ın yalnızca sabit listeye
bakması (Bölüm 59), terminalde `/plugin` komutunun olmaması. Ayrıca
`core/mcp/` (500 satır) `kararlar.md`'de kendine ait bir gerekçe
bölümüne sahip değil — bu oturumda dokunulmadı, ayrı bir iş.

## Ders

"Gözden geçir" istekleri en değerli sonucu, önceki bulguları tekrar
listelemek yerine **yeni bir açıdan** taramaktan alıyor — bu kez o
açı test-kapsamı haritası çıkarmaktı (`core/*.py` ↔ `tests/test_*.py`
eşleşmesi), önceki oturumların hiçbirinde yapılmamıştı.

---

# 65. Kabul Sistemi, Menü Entegrasyonu, Plugin Menü Künyesi, Kendi Arayüz Temeli

Kullanıcı dört şey istedi: (1) dışarıda yazılan Organ/Plugin dosyasını
otomatik tür tespitiyle kabul eden bir sistem, (2) Plugin'in sol panel
"meslek" menüsünde kategorize görünmesi, (3) her plugin'in yanında
düzenlenebilir bir menü künyesi (json), (4) plugin'in kendi arayüzü
varsa aktif edilince popup açılması.

## 65.1 Önce Bir Ön-Koşul Bulundu: `menuler()` Plugin'e Hiç Bakmıyordu

İstek 2'yi uygulamaya başlamadan önce kod okundu: `core/arayuz/sunucu.py`
`menuler()` (sol panel "meslek menüleri"ni üreten fonksiyon) yalnızca
`self.defter.nodelar`'ı geziyordu — Plugin'in `menu` alanı doluysa bile
sol panelde **hiç görünmüyordu**. Bu, istek 2 ve 3'ün üzerine
kurulacağı temeldi; önce bu düzeltildi. Artık `menuler()` Node ve
Plugin'i TEK listede, `tur` alanıyla ayırt edilebilir şekilde
birleştiriyor; Plugin'ler için `calisabilir`/`eksik` bilgisi de taşınıyor
(frontend isterse "eksik bağımlılık" rozetini gösterebilir — bu turda
frontend'e dokunulmadı).

## 65.2 Kabul Sistemi (`core/kabul.py`, `kabul/`)

`core/node_yazar.py`'nin `statik_denetim`'i (AST üzerinden, kod hiç
ÇALIŞTIRILMADAN denetleme — B-01/B-02 disipliniyle aynı aile) üçe
genelleştirildi: bir dosyanın taban sınıfı `Node`/`Plugin`/`GirdiOrgani`
adlarından hangisiyse o türe göre denetleniyor (`ad` deseni, ilgili
zorunlu metodun tanımlı olup olmadığı — `calistir` ya da `baslat` —
Node için ayrıca mevcut ağırlık/gerekçe rubriği). Yasaklı import
kontrolü (`core.dispatcher`, `core.pipeline` vb.) üç tür için de aynen
uygulanıyor — kullanıcının "dışarıdan yazılan Node'lara karşı kendini
korumuş olur" beklediği tam olarak bu.

`kabul/` klasörü bootstrap'ta, organ/node/plugin taramalarından ÖNCE
taranıyor (`tara_ve_yerlestir`) — böylece o açılışta kabul edilenler
aynı taramada görünür. Geçerli dosya doğru klasöre TAŞINIR (kopyalanmaz);
geçersiz dosya `kabul/` içinde kalır, sebebi loglanır — hiçbir şey
sessizce silinmez ya da sessizce kurulmaz. `/kabul` terminal komutu
restart beklemeden anlık tarama tetikler (etkisi yine de bir sonraki
açılışta devreye girer — canlı yeniden-kayıt riske değmeyecek kadar
karmaşıktı, mevcut `/organ ac` gibi "sonraki açılışta" deseni
korundu). 15 test — üç türün de doğru tespiti, üç ret senaryosu
(sözdizimi hatası, tanınmayan sınıf, yasaklı import, eksik zorunlu
metot, geçersiz ad), hedefte çakışma, kodun gerçekten hiç
çalıştırılmadığının doğrulanması.

## 65.3 Plugin Menü Künyesi (`<ad>.menu.json`)

`ParcaDefteri._plugin_kaydet` artık her plugin için yanında bir
`<ad>.menu.json` arıyor: yoksa kod içindeki `menu`/`baslik`/`ust_menu`
değerleriyle oluşturuyor (kullanıcının düzenleyeceği bir başlangıç
noktası); varsa içindeki alanlar plugin nesnesinin ÜZERİNE yazılıyor
(kısmi de olabilir — yalnızca dosyada yazan alanlar değişir). Yeni bir
menü adı yazılırsa ekstra bir "menü oluştur" adımı GEREKMİYOR —
`menuler()` zaten sabit bir kategori listesi tutmuyor, hangi
plugin/Node hangi `menu` değerini taşıyorsa kategori ondan türüyor.
Bozuk json kaydı engellemiyor, yalnızca uyarı basıp kod içi
değerlerle devam ediyor. 5 test.

## 65.4 Plugin'in Kendi Arayüzü — Yalnızca Backend

`Plugin.arayuz_dosyasi` (opsiyonel, boş varsayılan) eklendi — dolu ise
plugin'in `.py` dosyasıyla aynı klasörde o adda bir `.html` beklenir.
`arayuz.plugin_arayuzu(ad)` bu dosyanın içeriğini döner; yol kaçışına
(`/`, `\`, `..`) karşı korumalı — plugin kendi klasörünün dışına
çıkamaz. `/api/plugin/arayuz?ad=...` (GET) eklendi. `_plugin_listesi()`
artık `ozel_arayuz: bool` taşıyor.

**Bilerek yapılmayan:** frontend'in bunu gerçekten popup/modal olarak
açması. `core/arayuz/sayfa.html` + `nodeler.html` toplam 957 satır,
bu oturumda hiç okunmadı — kör bir JS/HTML değişikliği yapmak yerine
backend'i sağlam bırakıp bu kısmı açıkça "yapılmadı" diye işaretlemek
tercih edildi. 5 test yalnızca backend'i doğruluyor (HTML döndürme,
yol kaçışı reddi, olmayan dosya/plugin hatası) — popup'ın gerçekten
açılması test edilmedi çünkü henüz yazılmadı.

## Test

467 test, hepsi geçiyor (442 + 25 yeni: kabul 15, menü json 5, plugin
arayüzü backend 5).

## Açık Kalan

- Frontend popup entegrasyonu (65.4) — en büyük eksik, ayrı bir iş.
- `/kabul tara` restart beklemeden canlı yeniden-kayıt yapmıyor,
  yalnızca dosyayı taşıyıp "sonraki açılışta" diyor — bilinçli, risk/
  fayda dengesizdi.
- Kabul sisteminin dışarıda gerçekten üretilmiş bir dosyayla hiç
  denenmedi (yine bu kutunun sınırı — internet yok, dışarıdaki sohbete
  hiç erişilemedi).

## Ders

Bir özellik istendiğinde önce "bunun üzerine kurulacağı temel gerçekten
var mı" diye kod okunmalı — Bölüm 65.1 tam olarak bunu gösterdi: menü
kategorisi isteği, altındaki fonksiyonun Plugin'e hiç bakmadığı
bulunmadan uygulansaydı, hiçbir yerde görünmeyen bir özellik inşa
edilmiş olurdu.

---

# 66. Frontend Popup Bağlandı

Bölüm 65'in en büyük açığı kapatıldı: Plugin'in kendi arayüzünün
gerçekten popup olarak açılması.

## 66.1 Önce Bir Kod Hatası Bulundu

`core/arayuz/sayfa.html` (576 satır, bu oturumda ilk kez okundu)
incelenirken şu çıktı: `aracCalistir(node)` — menüden bir araç
çalıştıran fonksiyon — **her zaman** `/api/node`'a POST atıyordu,
`node.tur` ne olursa olsun. Yani Bölüm 65.1'in `menuler()` düzeltmesi
Plugin'leri sol panelde GÖRÜNÜR yapmıştı ama TIKLANINCA çalışmıyordu —
Plugin `/api/node`'da bulunamadığı için hata dönerdi. Önce bu
düzeltildi: `aracCalistir` artık `node.tur === "plugin"` ise
`/api/plugin`'e, değilse `/api/node`'a gidiyor.

## 66.2 Popup

`aracSec(node, dugme)`'ye bir dal eklendi: `node.tur === "plugin" &&
node.ozel_arayuz` ise normal parametre formu yerine tek bir "Aç"
düğmesi gösteriliyor. Tıklanınca `window.open(...)` — Node ekranının
zaten kullandığı ("ayrı pencere, sohbetin akışını kesmesin") aynı
desen — `/api/plugin/arayuz?ad=...&jeton=...`'i açıyor.

Backend tarafı da değişti: `/api/plugin/arayuz` artık JSON değil, ham
HTML döndürüyor (`_html_yolla`, `_sayfa_yolla`'nın aynı deseni) —
`window.open` bir JSON gövdesine değil, doğrudan render edilecek bir
sayfaya gitmeli. Hata durumu da JSON değil, okunabilir küçük bir HTML
sayfası (kaçışlanmış, XSS'e kapalı) — popup'ta ham `{"hata": ...}`
görünmesin diye.

## 66.3 Doğrulama

JS'i gözle denetlemek yetmedi: script bloğu dosyadan çıkarılıp
`node --check` ile gerçekten sözdizimi doğrulandı (bu kutuda Node.js
kurulu çıktı). Ayrıca gerçek `Arayuz` sunucusu ayağa kaldırılıp servis
edilen sayfa HTTP üzerinden çekildi — jeton doğru gömülü, yer tutucu
kalmamış, yeni kod gerçekten sayfada. 3 yeni HTTP-seviyesi test
(`/api/plugin/arayuz`'un ham HTML döndürdüğü, hatanın da HTML olduğu,
hata mesajının kaçışlandığı). **470 test, hepsi geçiyor.**

**Test edilmeyen tek şey:** gerçek bir tarayıcıda popup'ın görsel
olarak açılıp açılmadığı — bu kutuda tarayıcı yok. Kod, sözdizimi ve
sunucu yanıtı doğrulandı; tıklama deneyimi doğrulanmadı.

## Ders

Bölüm 65'te "frontend'e dokunmadım, riske girmeyeyim" denmişti — doğru
bir temkindi, ama kod okununca ortaya çıkan şey bir "eksik özellik"
değil, **var olan bir kod hatasıydı** (`aracCalistir`'in Plugin'i hiç
tanımaması). Temkin, incelemeyi ertelemenin gerekçesi olmamalı; bu
kez inceleyip düzeltmek, tahmin etmekten daha güvenliydi.

---

# 67. `/organ <ad> ac` Sabit Liste Boşluğu Kapatıldı

Bölüm 59'da bulunmuş, Bölüm 64 ve 65'te tekrar "bilinçli ertelendi"
diye kaydedilmiş boşluk artık kapatıldı. Kullanıcının "uzun olanlardan
biriyle devam et" isteğiyle seçildi — çünkü tam olarak Bölüm 65'te
kurulan kabul sistemini yarım bırakan şeydi: dışarıdan bir organ
`kabul/` ile kurulabiliyordu ama `/organ <ad> ac` onu tanımıyordu.

## Değişiklik

`core/io_interface.py`:

- `_tum_organ_adlari()` eklendi — `ORGAN_KAYIT` (gövdeyle gelen) ile
  `self.parca_defteri.organlar` (klasörden taranan) birleşimini döner.
- `_handle_organ_command`'ın hem listeleme hem "böyle bir organ var
  mı" kontrolü bu birleşik listeye bakıyor artık.
- `_organ_eksigi` `@staticmethod`'dan instance metoda çevrildi:
  `organ_olustur(ad) or defterden_organ(ad, self.parca_defteri)` —
  bootstrap.py'nin organ bağlama sırasıyla birebir aynı iki kaynak.
  Bu sayede dışarıda yazılan bir organın "açıldı ama şu an çalışamaz"
  mesajı, o organın KENDİ `bagimliliklari_dene()`'sinden geliyor —
  önceden bu hiç çağrılmıyordu, yalnızca `organ_olustur` sabit listeye
  bakıp `None` dönerdi.

3 yeni test (`tests/test_govde.py`, `TestOrganCommand`): dışarıdan
taranan bir organın listelenmesi, açılabilmesi, ve eksik bağımlılık
mesajının doğru organın kendi kontrolünden geldiğinin doğrulanması —
sahte bir `Eksik` istisnası fırlatan organla.

## Belgeler Güncellendi

`ORGAN_YAZMA.md` Bölüm 5'teki artık geçersiz `ayarlar.yaml` geçici
çözüm talimatı kaldırıldı; `GOZ_ORGANI.md`'nin teslim cümlesi de aynı
şekilde güncellendi. Yol boyunca `ORGAN_YAZMA.md`'nin giriş
tablosundaki küçük bir hata da bulundu ve düzeltildi (Bölüm 5 yerine
6 olmalıydı — "sorulunca bakan organ" içeriği fiilen Bölüm 6'da).

## Test

472 test, hepsi geçiyor (470 + 3 yeni — `bootstrap.py` ya da diğer
organ/plugin testlerinde regresyon yok).

## Açık Kalan

Terminalde `/plugin` komutu hâlâ yok — bu, ayrı bir iş (Plugin'in
menüden/Dispatcher'dan çalıştığı iki yol zaten var, yalnızca
terminalden elle tetikleme eksik). `core/mcp/`'nin gerekçesizliği de
hâlâ ele alınmadı.

## Ders

"Bilinçli ertelendi" üç kez tekrar edilen bir not, dördüncü kez
tekrarlanmaması gereken bir sinyaldi — özellikle üzerine yeni bir
sistem (kabul, Bölüm 65) kurulduğunda, o sistemin değerini kısıtlayan
bir boşluk artık "küçük" sayılamaz.

---

# 68. OCR'ın Menüden Çalışmadığı Varsayımı Yanlıştı

"Uzun olanlardan devam et" denince `/api/node`/`/api/plugin`'in görsel
yükleme desteklemediği, bu yüzden OCR'ın (`resim_metne`) menüden
çalıştırılamayacağı varsayımı ele alınacaktı. Kod okunmadan iş
başlamadı — `nodes/resim_metne.py` okundu ve varsayım **çürüdü**.

## Bulgu

`resim_metne` bir `dosya_yolu` PARAMETRESİ alıyor, görseli DİSKTEN
kendisi okuyup base64'e çeviriyor (`yol.read_bytes()`). HTTP üzerinden
bir görsel yüklenmesine hiç gerek yok — Node zaten kullanıcının kendi
makinesinde, dosya zaten oradaki bir diskte. "Görsel yükleme API'si
eksik" doğru bir gözlemdi ama "o yüzden OCR menüden çalışmaz" sonucu
yanlıştı — iki farklı şeydi, biri diğerini gerektirmiyordu.

## Doğrulama

Gerçek `NodeYurutucu` (gerçek ayrı süreç, B-01) + gerçek `resim_metne`
Node'u + sahte ama doğru-davranan bir `model_client` ile uçtan uca
denendi: 1x1 gerçek bir PNG diskte oluşturuldu, `arayuz.node_calistir`
çağrıldı, alt süreç sınırını aşıp ana süreçteki model_client'e doğru
baytlarla ulaştığı doğrulandı (`gorsel_sor` çağrıldı, `send` değil).
İlk denemede `NodeYurutucu`'ya `model_client` vermeyi unutmuştum
("model istemcisi yok" hatası) — bu da ayrıca gösterdi ki test gerçek
kod yolundan geçiyordu, sahte bir kısayoldan değil.

`tests/test_ocr_menu.py` — 3 test: başarılı senaryo (doğru bayt, doğru
metot), olmayan dosya, desteklenmeyen uzantı.

`DEVIR.md`'nin OCR satırı düzeltildi — "denenmedi" yerine "menüden
çalıştığı doğrulandı, yalnızca gerçek görme modeliyle kalite hâlâ
denenmedi."

## Test

475 test, hepsi geçiyor (472 + 3 yeni).

## Ders

Bir "eksik" iki farklı iddiayı birleştirebilir: biri doğru (görsel
yükleme API'si yok), biri ondan çıkarılmış ama yanlış (o yüzden OCR
çalışmaz). Kod okumadan ikinciyi kabul etmek, Bölüm 56/57/58/59/64/65'in
aynı dersini altıncı kez değil, bu kez TERSİNDEN doğruluyor: bazen
"eksik" sandığın şey aslında zaten çözülmüş.

---

# 69. Terminalde `/plugin` Komutu

Son açık kalan küçük madde kapatıldı: terminal kullanıcısı artık
Plugin'leri listeleyip elle çalıştırabiliyor.

## Gerekçe

Plugin iki yoldan çalışıyordu: menüden elle (Bölüm 58) ve sohbetten
doğal dille (`tetik_ifadesi` doluysa, Dispatcher). Ama `tetik_ifadesi`
boş bırakılmış — yani bilerek yalnızca menüden çalışsın diye
tasarlanmış — bir plugin, tarayıcı arayüzü hiç açılmamış bir terminal
oturumunda **tamamen ulaşılamaz** kalıyordu. Bu, Node'da olmayan bir
sorun çünkü Node zaten yalnızca Dispatcher üzerinden (dolaylı) veya
`/node yaz`/`/node yukle` gibi yönetim komutlarıyla ulaşılıyor —
Node'un da aslında "elle çalıştır" komutu yok, yalnızca Plugin'in
özel olarak menüye bağımlı bir çalışma yolu vardı.

## Uygulama

`/plugin` (argümansız) kurulu plugin'leri künyeleriyle listeler
(eksik bağımlılık varsa gösterir). `/plugin <ad> [...]` çalıştırır:

- `anahtar=değer anahtar2=değer2` biçimindeyse parametre sözlüğü
  olarak ayrıştırılır.
- Değilse tamamı `_metin` olarak gider — `girdi.parametre(ad,
  girdi.metin)` örüntüsünü kullanan plugin'ler için (bkz.
  `PLUGIN_YAZMA.md` Bölüm 7.5).

Çalıştırma, `Arayuz.plugin_calistir()`'i (menüdekiyle birebir aynı yol,
B-01 korumalı Node çağrıları dahil) yeniden kullanıyor —
`_plugin_arayuz_koprusu()` sunucuyu BAŞLATMADAN yalnızca nesneyi kurar.
`/arayuz` zaten açıksa onu tekrar kurmadan kullanır (ikinci bir HTTP
sunucusu açılmasın diye) — bu, testte `core.arayuz.Arayuz`'un
çağrılmadığı doğrulanarak kilitlendi.

## Test

8 yeni test (`tests/test_plugin_command.py`): boş liste mesajı, liste
+ eksik bağımlılık gösterimi, olmayan plugin, serbest metinle çalışma,
anahtar=değer ayrıştırma, eksik bağımlılıkla çalıştırma hatası, ve
`/arayuz` açıkken ikinci bir Arayuz kurulmadığının doğrulanması.
**483 test, hepsi geçiyor** (475 + 8).

## Açık Kalan

`core/mcp/`'nin (500 satır) hâlâ kendine ait bir "neden" bölümü yok —
tek kalan belgelenmemiş alt sistem.

## Ders

Node'un da aslında terminalden "elle çalıştır" komutu olmadığı
(yalnızca Dispatcher/yönetim komutları var) fark edilince, `/plugin`'in
tasarımı netleşti: Node'a tam simetri aramak yanlış hedefti, asıl
sorun "menü-bağımlı tasarlanmış bir plugin'in tarayıcısız erişilemez
olması"ydı — hedef doğru tanımlanınca çözüm küçüldü.

---

# 70. `core/mcp/` — Eksik Olan Gerekçe Kaydı

Bölüm 64'te bulunan son belgelenmemiş alt sistem: `core/mcp/` (502
satır, `istemci.py` + `kopru.py`) hiçbir zaman kendi "neden böyle
yapıldı" bölümünü almamıştı — yalnızca başka bölümlerde geçişte adı
geçiyordu. Kod baştan sona okundu; bu bölüm o eksik kaydı tutuyor.

## 70.1 Ne Yapıyor

MCP (Model Context Protocol), dış araç çağırmanın fiilî açık standardı
— dosya sistemi, git/GitHub, Postgres, tarayıcı gibi hazır sunucular
var. `core/mcp/istemci.py` bu sunuculara **SDK bağımlılığı eklemeden**
bağlanıyor: sunucular stdio üzerinden JSON-RPC 2.0 konuşuyor
(`subprocess` + satır başına bir JSON mesajı), bu yüzden `subprocess`
ve `json`'dan fazlası gerekmiyor — gövdenin iki paketlik bağımlılık
listesi (`requests`, `PyYAML`) bozulmuyor.

`core/mcp/kopru.py` bir adım ileri gidiyor: bir MCP aracının şeması
(`name`, `description`, `inputSchema`) Node sözleşmesine (`ad`,
`tetik_ifadesi`, `parametreler`) neredeyse birebir eşleniyor, bu
yüzden her MCP aracı **otomatik olarak bir Node'a çevriliyor** —
dosya/git/veritabanı Node'larını elden yazmak gerekmiyor.

## 70.2 MCP'nin Getirmediği Üç Şey, Nasıl Dolduruluyor

- **`agirlik`** — MCP'de yok, `config.yaml`'da sunucu bazında
  belirleniyor, varsayılan `hafif`.
- **`gerekce`** — MCP'de yok, otomatik olarak "MCP sunucusundan geldi:
  `<sunucu>/<araç>`" yazılıyor; ithal Node'lar `mcp = True` alanıyla
  elle yazılanlardan ayrı işaretleniyor.
- **`tetik_ifadesi`** — MCP'de yalnızca uzun `description` var, ilk
  cümlesi kısa tetik ifadesi olarak kullanılıyor.

## 70.3 En Önemli Karar: Yazma Araçları Varsayılan Kilitli

MCP sunucuları gövdenin `kod_alani` sınırını TANIMAZ — kendi
yetkileriyle çalışırlar (bir dosya sistemi sunucusu, gövdenin izin
verdiği dizinin dışına da yazabilir). Bu yüzden `yazma_araci_mi()`
sezgisel bir sınıflandırıcı: araç adının kökü (`write`, `delete`,
`sil`, `olustur`...) yazma köküyse ya da MCP şemasının kendi
`destructiveHint`'i varsa YAZMA sayılır; **emin olunamayan araç da
yazma sayılır** — yanılma yönü kasıtlı olarak güvenli tarafa. Yazma
yetkili bir araç, `/mcp izin <arac>` ile açıkça izin verilmeden
çalışmayı reddediyor (`NodeHatasi`).

## 70.4 Gizli Bilgi Asla Dosyaya Yazılmaz

Sunucu ortam değişkeni istiyorsa (örn. `GITHUB_PERSONAL_ACCESS_TOKEN`)
`config.yaml`'a değer olarak `"$GITHUB_TOKEN"` yazılır — `$` ile
başlayan değerler gerçek kabuk ortamından okunur, token dosyada asla
durmaz. Eksikse sunucu sessizce yarım çalışmaz, `McpHatasi` ile hangi
değişkenin eksik olduğu söylenir.

## 70.5 Varsayılan Kapalı, Bir Sunucu Patlarsa Diğerleri Etkilenmez

Her MCP sunucusu `config.yaml`'da `acik: false` ile başlar (organ
deseniyle aynı ilke — dışarıya açılan her yetki varsayılan kapalı).
`McpKoprusu.bagla()` sunucuları TEK TEK dener; biri başlatılamazsa ya
da `tools/list` patlarsa o sunucu `hatalar` listesine düşer, gövde
düşmez, diğer sunucular etkilenmez.

## 70.6 Zaten Test Edilmişti

Bu bölümün asıl bulgusu şu: `core/mcp/` **belgelenmemiş** olabilirdi
ama **test edilmemiş değildi**. `tests/test_mcp_nodeyazar.py`'de 25
MCP-özel test var (`TestMcpIstemci`, `TestYazmaSiniflandirma`,
`TestMcpKoprusu`, `TestMcpOrtam`) — ve bunlar sahte değil, **gerçek
bir MCP sunucusuna karşı** çalışıyor: stdio üzerinden JSON-RPC konuşan
küçük bir Python betiği, gerçek bir alt süreç olarak başlatılıp
`initialize`/`tools/list`/`tools/call` protokolü uçtan uca sınanıyor.

## Kapsam Dışı (Bilinçli)

Modülün kendi docstring'i zaten söylüyor: HTTP/SSE taşıması, MCP
Prompts, MCP Resources, bildirim akışı — bugün yalnızca araç listeleme
ve araç çağırma var.

## Ders

Bölüm 56-69'un tekrarladığı "kod okumadan tahmin etme" dersinin bu
kez ters yönü: `core/mcp/`'yi "muhtemelen eksik/test edilmemiş bir
alt sistem" diye varsaymak da bir tahmindi. Okunduğunda ortaya çıkan
şey bir kod eksiği değil, yalnızca bir **kayıt** eksiğiydi — kod zaten
düşünülerek yazılmış, test edilmiş, belgelenmişti (`config.yaml`'daki
yorumlar zaten oldukça açıklayıcı); eksik olan tek şey kararlar.md'nin
kendi geleneğiydi.

---

# 71. Kabul Sistemi Yardımcı Dosyayı Unutuyordu

Kullanıcı için popup'ı gerçekten deneyecek bir test dosyası
hazırlarken bulundu: bir plugin'in `arayuz_dosyasi` alanı doluysa
(Bölüm 65-66), `kabul/` bu plugin'i doğru tanıyıp `.py` dosyasını
`pluginler/`e taşıyordu ama **yanındaki `.html` dosyasını kabul/'de
unutuyordu**. Sonuç: plugin kurulu görünürdü ama "Aç" düğmesine
basınca `plugin_arayuzu()` dosyayı YENİ konumda (`pluginler/`) arar,
bulamaz, "bulunamadı" hatası verirdi — sessiz değil ama şaşırtıcı bir
kırılma.

## Düzeltme

`KabulSonucu`'na `yardimci_dosya` alanı eklendi — `denetle()`, Plugin
için AST'den `arayuz_dosyasi` alanını okuyup buraya yazıyor.
`tara_ve_yerlestir()`, ana `.py` dosyasını taşıdıktan sonra bu alan
doluysa aynı adı `kabul/`de arıyor, varsa AYNI hedefe birlikte
taşıyor. Yoksa engellemiyor — plugin yine kuruluyor, yalnızca kendi
arayüzü olmadan (menüde normal parametre formu görünür), sebep
loglanıyor.

2 yeni test: yardımcı dosyanın birlikte taşındığı, eksikse plugin'in
yine de kurulduğu. **485 test, hepsi geçiyor.**

## Ders

Bir önceki oturumda ("test dosyası hazırla") gerçek bir kullanım
senaryosu kurmaya çalışmak, birim testlerin kaçırdığı bir etkileşim
hatasını (iki ayrı özelliğin — kabul sistemi ve kendi arayüzlü
plugin — kesişimi) ortaya çıkardı. İkisi ayrı ayrı test edilmişti,
birlikte hiç denenmemişti.

---

# 72. Popup Hiç Tetiklenemezdi — `menuler()` `ozel_arayuz`'u Göndermiyordu

Bölüm 71'in test dosyasını (`not_defteri.py` + `.html`) gerçek bir
sunucuyla uçtan uca denerken bulundu: sol paneli besleyen `menuler()`
fonksiyonu, `ozel_arayuz` alanını **hiç göndermiyordu** — yalnızca
ayrı bir listeleme fonksiyonu (`_plugin_listesi`, Node ekranında
kullanılan) gönderiyordu. Sonuç: `sayfa.html`'deki popup tetikleyicisi
(`node.tur === "plugin" && node.ozel_arayuz`) `menuler()`'in verisiyle
çalıştığı için **hiçbir zaman gerçek olamazdı** — Bölüm 66'da "gerçek
sunucuyla doğrulandı" denen popup özelliği, sol panelden asla
tetiklenemezdi. JS sözdizimi ve HTTP yanıtı doğruydu (Bölüm 66'da
doğrulanan buydu) ama besleyen veri eksikti — o zaman bu spesifik
alan kontrol edilmemişti.

## Düzeltme

`menuler()`'in Plugin dalına tek satır eklendi:
`"ozel_arayuz": bool(getattr(plugin, "arayuz_dosyasi", ""))`.

## Doğrulama — Gerçek Sunucuyla, Üç Adımda

1. `arayuz.menuler()` → `not_defteri` girişinde `ozel_arayuz: True`.
2. `GET /api/plugin/arayuz?ad=not_defteri` → gerçek HTML, `text/html`.
3. `POST /api/plugin` → `kelime_say` Node'u gerçekten çağrıldı, doğru
   sonuç döndü ("Kaydedildi. Kelime sayısı: 4").

Kalıcı regresyon testi eklendi (`tests/test_arayuz.py`,
`TestMenu.test_menu_plugin_ozel_arayuzu_dogru_bildirir`) — `ozel_arayuz`
alanının hem dolu hem boş durumda doğru geldiğini kilitliyor. **486
test, hepsi geçiyor.**

## Teslim Edilen Test Dosyası

`pluginler/not_defteri.py` + `pluginler/not_defteri.html` — kullanıcının
gerçek tarayıcısında popup'ı deneyebileceği, kendi arayüzü olan bir
plugin. Model çağırmıyor (yalnızca `kelime_say` Node'unu çağırıyor),
`metin_analiz.py`'nin izlediği "önce boruları sına" deseninin aynısı.

## Ders

Bölüm 66'da "gerçek sunucu ayağa kaldırılıp servis edilen sayfa HTTP
üzerinden çekildi" denmişti — DOĞRUYDU ama eksikti: sayfanın kendisi
doğrulandı, sayfanın İÇİNDEKİ VERİNİN (menuler()'in döndürdüğü JSON)
doğruluğu doğrulanmadı. "Sunucu çalışıyor" ile "sunucunun döndürdüğü
veri doğru" iki ayrı iddia — biri doğrulanınca diğeri otomatik
doğrulanmış sayılmamalı. Kullanıcının "test dosyası hazırla" isteği,
tam olarak bu ayrımın gözden kaçtığı yeri buldu.

---

# 73. Test Kılavuzu

Kullanıcı gerçek makinesinde sınamak için tek, öncelik sıralı bir
belge istedi. `TEST_KILAVUZU.md` yazıldı — dokuz madde, en risksizden
(model gerektirmeyen `metin_analiz`) en uzuna (dışarıda yazdırılması
gereken göz organı) sıralı. Her madde: tam komut, beklenen sonuç, ve
"bir şey ters giderse ne getir" bilgisi.

`DEVIR.md`'deki bayat "418 geçmeli" test sayısı da bu sırada
düzeltildi (486 olmalıydı, en son güncellenişinden beri üç bölüm
geçmişti fark edilmeden).

## Ders

Bu, kod değişikliği olmayan bir bölüm — ama Bölüm 72'nin dersini
doğruluyor: bir belgenin "en son ne zaman gerçeğe bakıldığı" ayrı
takip edilmezse, aradaki her düzeltme onu biraz daha bayatlatıyor.
DEVIR.md'nin kendisi bile, defalarca güncellenmiş olmasına rağmen,
tek bir sayı satırında geride kalabiliyor.

---

# 74. Test Kılavuzuna "Olası Sonuçlar" Eklendi

Kullanıcı doğru bir eksik fark etti: `TEST_KILAVUZU.md` yalnızca tek
bir ideal "Beklenen" sonuç yazıyordu, gerçekte çıkabilecek farklı
sonuçları ve bunların ne anlama geldiğini yazmıyordu. Dokuz maddenin
hepsine "Olası Sonuçlar" eklendi — her biri için gerçekçi 3-5
alternatif (hata mesajları, yarım çalışma, beklenmedik davranış) ve
her birinin **mekanizma hatası mı yoksa ortam/model kalitesi meselesi
mi** olduğuna dair bir ayrım.

## Ders

Bir test kılavuzunun değeri "başarılı olursa ne görürsün"de değil,
"başarısız olursa hangi başarısızlık neyi işaret eder"de. Yalnızca
ideal sonucu yazmak, kullanıcıyı beklenmedik bir çıktı karşısında
tek başına bırakır — tam da bu konuşmanın kendi deseni (Bölüm 68'de
"eksik" sanılan bir şeyin aslında çalıştığı, Bölüm 72'de "çalışıyor"
sanılan bir şeyin aslında hiç tetiklenemediği bulunması) bunun neden
önemli olduğunu zaten göstermişti.

---

# 75. Tarayıcı Sohbetinde Slash Komutları Hiç Çalışmıyordu

Kullanıcı gerçek makinesinde test etti (ilk kez!) ve şunu buldu:
tarayıcıda `/kabul`, `/plugin` gibi bir komut yazınca model "Anladım,
size nasıl yardımcı olabilirim?" gibi genel bir cevap veriyordu —
komut hiç çalışmıyordu. Terminalde aynı komutlar sorunsuzdu.

## Kök Sebep

`Arayuz.sohbet()` doğrudan `self.pipeline.handle(mesaj)`e gidiyordu.
Terminaldeki `IOInterface._loop()` her mesajı önce `_handle_command()`e
sokuyor, yalnızca tanınmayan bir şeyse modele gönderiyordu — bu katman
tarayıcı yolunda hiç yoktu. `sohbet()`'in kendi docstring'i
"Terminaldeki akışın aynısı" diyordu; bu **doğru değildi**, hiç
sınanmamıştı.

## Düzeltme

`IOInterface.komut_calistir_ve_yakala(mesaj)` eklendi: mesaj `/` ile
başlıyorsa `_handle_command()`i `redirect_stdout` ile sarıp bastığı
metni yakalayıp döner; komut değilse (ya da tanınmıyorsa) `None`
döner. `/exit` özel olarak engellendi — tarayıcıdan tetiklenirse
sunucu thread'ini öldürmemesi için ("Tarayıcıdan çıkış yapılamaz"
mesajı döner).

`Arayuz.__init__`e `komut_koprusu=None` parametresi eklendi.
`sohbet()` artık önce köprüyü dener, `None` dönerse (komut değilse)
eskisi gibi `pipeline.handle()`e düşer. `IOInterface._handle_arayuz()`
gerçek `Arayuz` kurulumuna `komut_koprusu=self.komut_calistir_ve_yakala`
veriyor.

7 yeni test: komut yakalama (tanınan/tanınmayan/komut-olmayan/exit),
ve `Arayuz.sohbet()`in doğru yönlendirdiği (köprü varken/yokken,
komut/normal mesaj).

---

# 76. OCR Gerçek Makinede 400 Bad Request Veriyordu

Kullanıcı `agir: llava:latest` kurmuştu (görme destekli) ama OCR yine
de `400 Client Error` ile patlıyordu.

## Kök Sebep

`nodes/resim_metne.py`'nin `agirlik = "hafif"` alanı vardı.
`core/node_yurutucu.py`: `agirlik = getattr(node, "agirlik", "hafif")`
— Node'un HANGİ modeli kullanacağını bu alan belirliyor. Kullanıcı
`hafif: qwen2.5-coder:14b` (görme desteği YOK) ayarlamıştı; OCR
isteği bu yüzden görme desteği olmayan modele `images` alanıyla
gidiyordu, Ollama da haklı olarak reddediyordu.

## Düzeltme

`resim_metne.agirlik` → `"agir"`. Gerekçe kod içinde yorum olarak
kayıtlı: gövdenin hafif/agir ekseni görev DERİNLİĞİ için tasarlandı,
model YETENEĞİ (görme desteği) için ayrı bir kavram yok; kullanıcılar
pratikte görme destekli modeli `agir` yuvasına koyuyor (bu kullanıcı
da öyle yaptı), bu yüzden Node o kuralı izliyor.

`tests/test_ocr_menu.py`'ye bu spesifik regresyonu kilitleyen bir
doğrulama eklendi.

## Açık Kalan — Kavramsal Boşluk

Bu bir yama, tam çözüm değil: gövdenin "hangi model" seçimi yalnızca
iki eksenli (hafif/agir), "görme yeteneği gerekiyor" diye üçüncü bir
boyut yok. Farklı bir kullanıcı görme modelini `hafif`e koyarsa bu
Node yine yanlış modele gider. Gelecekte bir Node'un `gorsel_gerekli =
True` diye bir alanla ihtiyacını bildirip `health_check.py`nin bunu
kontrol etmesi düşünülebilir — bu oturumda yapılmadı, kapsam dışı.

---

# 77. Üst Menüdeki Plugin Tıklaması Hiç Çalışmıyordu

Kullanıcı: bir plugin'i üst menüye ekleyince, tıklayınca yalnızca
sohbet kutusuna "Metin Analiz: " yazıyor, çalıştırmıyor/arayüz
açmıyordu.

## Kök Sebep

`sayfa.html`'deki `sendPluginMesaj(p)` — Bölüm 58'den ÖNCEKİ bir
tasarımdı: sohbet kutusuna "Başlık: " yazıp kullanıcının elle
tamamlamasını, isteğin Dispatcher'dan geçmesini bekliyordu. Araçlar
panelindeki `aracSec`/`aracCalistir` (Bölüm 58, 66) hiç güncellenmedi
— iki ayrı, birbirinden habersiz tıklama yolu vardı.

Düzeltirken ikinci bir eksik çıktı: `_plugin_listesi()` (üst menünün
veri kaynağı) `tur` ve `etiket` alanlarını taşımıyordu —
`aracCalistir`in `/api/node` ile `/api/plugin` arasında seçim yaptığı
tam olarak `tur` alanı (Bölüm 66'nın orijinal hatasının aynısı, farklı
bir veri kaynağında).

## Düzeltme

`sendPluginMesaj` kaldırıldı, üst menü düğmesi artık `aracSec(p, b)`
çağırıyor — Araçlar panelindekiyle birebir aynı yol. `_plugin_listesi()`e
`"tur": "plugin"` ve `"etiket"` eklendi. JS sözdizimi `node --check`
ile doğrulandı, 2 yeni Python testi (`tur`/`etiket` alanlarının
gerçekten geldiğini kilitliyor).

---

# 78. Tek Komutla Açılış (`./1234`)

Kullanıcı isteği: "gövde klasöründeyken terminale 1234 yazınca tüm
gerekli adımları yapsın, direkt arayüzü açsın." `TEST_KILAVUZU.md`
Bölüm 0'daki dört elle adımı (venv aktivasyonu, ollama kontrolü,
main.py, `/arayuz`) tek betiğe indirdi.

`./1234` (ve okunaklı ismiyle `./baslat.sh`, ikisi de aynı içerik):
`.venv` yoksa açık bir kurulum mesajıyla durur; venv'i aktive eder;
ollama zaten çalışıyorsa dokunmaz, çalışmıyorsa arka planda başlatır
(port 11434'e Python'un kendi `urllib`iyle bakar, `curl` bağımlılığı
yok); `{ echo "/arayuz"; cat; } | python3 main.py` ile `/arayuz`'ü ilk
komut olarak gönderip sonra terminali gerçek kullanıcıya devrediyor.

**Bilinçli olarak yapmadığı:** 486 testin tamamını her açılışta
çalıştırmıyor (~60 sn gecikme, "aç ve kullan" adımı değil) —
istenirse `./1234 --test` ile açıkça istenebiliyor.

Her iki dal (`.venv` yok / ollama zaten çalışıyor / çalışmıyor) bu
kutuda ayrı ayrı sınandı; `main.py`nin gerçek etkileşimli döngüsü
sınanmadı (Ollama/gerçek proje seçimi gerektiriyor) — bu, kullanıcının
gerçek makinesinde görülecek.

## Ders (75-78 için ortak)

Dördü de "ben zaten sınadım, çalışıyor" dediğim şeylerin gerçek
kullanımda kırıldığı yerler — üçü (75, 76, 77) gerçek bir kullanıcı
oturumu olmadan ASLA görülemezdi: 75 ve 77 tarayıcı+terminal arasındaki
farkı, 76 gerçek bir model kombinasyonunu gerektiriyordu. Sahte
model/sahte tarayıcıyla test etmenin tavanı burada net görüldü.

---

# 79. `internet_arastir` Belirsiz İsimleri Tek Kişiymiş Gibi Sunuyordu

Gerçek kullanımda bulundu: "Tolga Tandoğan" arandığında sonuçlar
**6 farklı** LinkedIn profili ve **2 farklı** Instagram hesabı
gösteriyordu — ama Node bunların hepsini tek bir kişiymiş gibi
birleştirip kesin bilgi olarak sundu. Bu bir kullanışlılık sorunu
değil, bir **doğruluk** sorunu: yanlış kişiye ait bilgiyi doğru
kişininmiş gibi sunmak. Aynı zamanda `PLUGIN_YAZMA.md`'nin kendi
ilkesiyle ("sahte kesinlik üretme") çelişiyordu — yalnızca o ilke
`internet_arastir`'e hiç uygulanmamıştı.

## Düzeltme

Prompt'a iki kural eklendi: (1) sonuçlar aynı isimle eşleşen birden
fazla FARKLI kişi/varlık gösteriyorsa hepsi ayrı ayrı listelenmeli,
tek biri seçilip kesinmiş gibi sunulmamalı; belirsizse bu açıkça
söylenmeli; (2) sonuçlar yetersizse uydurma bilgi verilmemeli (zaten
vardı, korundu).

Ayrıca `derin` parametresi eklendi (`parametreler` sözlüğünde) —
Dispatcher, kullanıcı "derin araştır" gibi bir şey dediğinde bunu
`"evet"` olarak doldurabilir; Node bu durumda `AZAMI_SONUC_DERIN=12`
sonuç ister (normalde 5).

## Doğrulama

`internet_arastir.py`'nin Bölüm 56'dan beri hiç testi yoktu (yalnızca
elle sınanmıştı) — `tests/test_internet_arastir.py` ile 9 test
eklendi: boş sorgu, sonuç yok, ağ hatası, varsayılan/derin sonuç
sayısı, prompt'un belirsizlik talimatını gerçekten içerdiği, kaynakların
çıktıya eklenmesi, `girdi.metin` düşümü.

Ayrıca Dispatcher üzerinden UÇTAN UCA doğrulandı (sahte Karar Modu,
gerçek Node — `yurutucu=None` ile in-process, çünkü ayrı süreç gerçek
ağa çıkmaya çalışıp bu kutuda 403 alıyordu): Karar Modu `derin: "evet"`
döndürünce, `WebKaynagi.ara` gerçekten `adet=12` ile çağrıldı.

**Doğrulanmayan:** gerçek modelin yeni talimatı ne kadar iyi izlediği
— bu, prompt mühendisliğinin kalitesi, mekanizmanın doğruluğundan
ayrı bir soru. Kullanıcının gerçek makinesinde görülecek.

503 test, hepsi geçiyor (494 + 9).

---

# 80. Arayüzden Model Değiştirme

Kullanıcı isteği: "ağır ve hafif model elle arayüzden değişebilmeli."
`/model hafif|agir <ad>` yalnızca terminaldeydi.

## Uygulama

Backend, terminaldeki `_handle_model_command`'ın aynısı — kod tekrarı
değil, aynı mantığın (kurulu modeli oku, kısmi adı çöz, `config`e
anında yaz, `ayarlar.yaml`ya kalıcı yaz) `Arayuz` sınıfına taşınmış
hali: `model_bilgisi()` (mevcut hafif/agir + kurulu liste),
`model_ayarla(rol, ad)`. `GET /api/model`, `POST /api/model` eklendi.

Frontend: üst çubuktaki `hafif:`/`ağır:` rozetleri artık tıklanabilir
— tıklanınca kurulu modelleri listeleyen bir `<select>`e dönüşüyor,
seçim değişince `POST /api/model` gidiyor, sonuç rozette görünüyor.
Odağı kaybedince (blur) değişiklik yapmadan eski haline dönüyor.

## Doğrulama

Gerçek bir `Arayuz` sunucusu ayağa kaldırılıp uçtan uca denendi: kısmi
ad eşleşmesi ("llava" → "llava:latest"), `config` nesnesinin anında
güncellenmesi, `ayarlar.yaml`ya gerçekten kalıcı yazılması, GET ile
yeniden okununca değişikliğin göründüğü — hepsi doğrulandı. JS
sözdizimi `node --check` ile ayrıca doğrulandı. 9 yeni test (503'ten
512'ye).

Test yazarken kendi testimde iki hata buldum ve düzelttim: bir
girinti hatası (`with tempfile.TemporaryDirectory()` bloğu kapandıktan
sonra dosya okumaya çalışıyordum — `FileNotFoundError`) ve `port=0`
kullanımı (`Arayuz.baslat()` OS'un seçtiği gerçek portu `self.port`'a
yazmıyor, yalnızca çakışma olursa artırıyor — sabit bir port
kullanmak gerekiyordu).

## Ders

Testin kendisinde bulunan iki hata, test yazmanın da kod yazmak kadar
hataya açık olduğunu hatırlattı — "testler geçti" ile "doğru şeyi
test ettim" aynı şey değil; ilk çalıştırmada üç testin patlaması
(ikisi test dosyasının kendi hatasıydı, kodun değil) bunu gösterdi.
