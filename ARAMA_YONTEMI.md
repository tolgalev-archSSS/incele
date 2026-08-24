# İYİ ARAMA YAPMA YÖNTEMİ — KURAL SETİ
### (Az önceki 7 adımlık arama logundan çıkarılan genel prensipler)

> Bu belge, çıktıyı nasıl sunacağınla ilgili değil — **aramayı nasıl yapacağınla** ilgili. Az önceki araştırmada attığım 7 arama adımının arkasındaki mantığı genelleştirdim. Herhangi bir konuda araştırma yaparken bu sırayı ve bu teknikleri uygula.

---

## GENEL PRENSİP
Tek bir arama asla yeterli değildir. İyi bir araştırma; **genelden özele**, **keşiften doğrulamaya** doğru ilerleyen, her adımda bir öncekinin sonucuna göre şekillenen bir zincirdir. Aşağıdaki 6 arama türünü, bu sırayla kullan.

---

## 1) KEŞİF ARAMASI (her araştırmanın ilk adımı)
**Ne zaman:** Konunun neye benzediğini, hangi adayların var olduğunu henüz bilmiyorsan.
**Nasıl yazılır:** Cümle değil, anahtar kelime yığını yaz. İstenen sonucun türünü (open source, github, framework, tool vb.) sorguya doğrudan koy.
**Örnek (logdan):** `open source AI agent control computer natural language open files launch programs browser`
**Kural:** Sorgu bir soru değil, sonuç sayfasının başlığı gibi olmalı. Google/arama motoru "soru"ya değil "anahtar kelime örtüşmesine" göre çalışır.

## 2) ADAY DOĞRULAMA ARAMASI
**Ne zaman:** Keşif aramasında bir isim öne çıktıysa (örn. bir proje adı sürekli tekrar ediyorsa).
**Nasıl yazılır:** Adayın tam adını yaz + güvenilirlik sinyali kelimeleri ekle: `stars`, `reviews`, `github`, `alternative`, `pricing`.
**Örnek (logdan):** `Open Interpreter github stars reviews open source`
**Kural:** Her öne çıkan aday için ayrı, isme özel bir doğrulama araması yap — keşif aramasındaki tek bir cümleye güvenme. Yıldız sayısı, inceleme puanı gibi somut rakamları bu adımda topla.

## 3) İKİNCİ/ÜÇÜNCÜ ADAY İÇİN AYNI YÖNTEMİ TEKRARLA
**Ne zaman:** Keşif aramasında birden fazla güçlü aday çıktıysa.
**Nasıl yazılır:** Adım 2'deki kalıbı her aday için birebir tekrarla, tek bir aramayla yetinip diğerlerini atlama.
**Örnek (logdan):** `Self-Operating Computer Framework github OthersideAI stars`
**Kural:** Zamandan kazanmak için sadece ilk bulduğun adayı derinleştirmek cazip gelir — buna direnç göster. Her ciddi aday kendi doğrulama aramasını hak eder.

## 4) NİŞ/YEREL İHTİMAL KONTROLÜ
**Ne zaman:** İsteğin bir kısmı yerel/dile özgü olabilir (kullanıcının konuştuğu dilde özel bir çözüm var mı?).
**Nasıl yazılır:** Kullanıcının kendi dilinde, aranan spesifik eylemi tırnak içinde geçirerek ara (tam eşleşme için tırnak kullan).
**Örnek (logdan):** `açık kaynak Türkçe sesli komut oyun kontrol "sağa dön" "sola dön" ileri git program`
**Kural:** Bu aramayı atlama — sonucu boş çıksa bile "kontrol ettim, yoktu" diyebilmek değerlidir. Ama sonuç zayıfsa hemen 5. adıma geç.

## 5) ZAYIF SONUÇTA DİL/TERİM DEĞİŞTİRME
**Ne zaman:** Bir önceki arama alakasız/zayıf sonuç verdiyse.
**Nasıl yazılır:** (a) Dili değiştir (genelde İngilizceye geç), (b) sorguya **bilinen, somut bir ürün/marka adını çapa olarak ekle** — "X'e açık kaynak alternatif" kalıbı çok güçlü çalışır çünkü karşılaştırma/liste makalelerini tetikler.
**Örnek (logdan):** Türkçe arama zayıf sonuç verince → `Talon Voice open source game control github "no speech" alternative VoiceAttack open source`
**Kural:** Zayıf sonucu görüp aynı sorguyu farklı kelimelerle tekrar denemek yerine, önce **dili**, sonra **çapa kelimeyi** değiştir. Bilinen ticari bir ürünün adını "alternative"/"benzeri" ile birleştirmek, açık kaynak listelerini bulmanın en hızlı yoludur.

## 6) YENİ KATEGORİ İÇİN TEMİZ SAYFA AÇ
**Ne zaman:** İstek birden fazla farklı işi kapsıyorsa ve önceki aramalar sadece bir kısmını çözdüyse.
**Nasıl yazılır:** Önceki adayların/kelimelerin etkisinde kalmadan, o kategoriye özgü taze anahtar kelimelerle sıfırdan ara.
**Örnek (logdan):** `github open source file organizer sort rename files by type automation python`
**Kural:** Önceki aramalardaki kelimeleri yeni kategoriye taşımaya çalışma (ör. "voice" kelimesini dosya organizasyonu aramasına sızdırma) — her kategori kendi saf sorgusunu ister.

## 7) SON DOĞRULAMA / FACT-CHECK ARAMASI
**Ne zaman:** Sunmadan hemen önce, bir detayda (link, isim, sürüm, sahiplik) belirsizlik/çelişki fark edersen.
**Nasıl yazılır:** Orijinal kaynağı/yazarı isim isim ara + "repository url" / "official" gibi netleştirici kelimeler ekle.
**Örnek (logdan):** `"open-interpreter" github KillianLucas repository url`
**Kural:** Bu adımı atlarsan kullanıcıya yanlış/eski link verme riski alırsın. Bir proje yeniden adlandırılmış, fork'lanmış veya el değiştirmişse bunu sunumdan önce mutlaka teyit et.

---

## SORGU YAZIM TEKNİKLERİ (özet çek listesi)
- ❌ Soru cümlesi yazma → ✅ Anahtar kelime yığını yaz
- Sonuç türünü belirten kelimeyi ekle: `github`, `open source`, `framework`, `alternative`
- Güvenilirlik sinyali kelimesi ekle: `stars`, `reviews`, `pricing`
- Tam eşleşme gerekiyorsa tırnak `" "` kullan
- Bilinen bir ürünü çapa yaparak arama: `[ünlü ürün] alternative open source`
- Zayıf sonuç = arama tekniğini değiştirme sinyali (aynı sorguyu tekrar deneme, kelimeyi/dili değiştir)
- Sunumdan önce kritik detayları (link, isim) ayrı bir doğrulama aramasıyla kontrol et

## ARAMA SIRASI (şablon)
```
1. Keşif araması              → geniş, kategori seviyesinde
2. Aday 1 doğrulama            → isim + stars/reviews
3. Aday 2 doğrulama            → isim + stars/reviews
4. Niş/yerel dil kontrolü      → kullanıcının dilinde, tırnaklı
5. Zayıfsa: dil/çapa değiştir  → İngilizce + "alternative" kalıbı
6. Yeni kategori(ler)          → taze, saf anahtar kelimeler
7. Son doğrulama               → isim + "repository url"/"official"
```
Kategoriler arttıkça 6. adımı tekrarla; her yeni kategori kendi 1-2-3 mini döngüsünü (keşif → doğrulama) yaşayabilir.
