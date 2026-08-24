# GENEL ARAŞTIRMA VE KARŞILAŞTIRMA SİSTEMİ — KURAL SETİ (v2)

> **Kullanım:** Bu dosyanın tamamını kopyala, en alttaki "İSTEK" bölümüne ne istediğini yaz (program, araç, ürün, hizmet, kütüphane — ne olursa olsun), sonra yeni bir sohbete gönder. Sistem, aşağıdaki fazları **karmaşıklığa göre ölçeklenerek** uygulayarak hem şeffaf arama dökümünü hem de karşılaştırmalı sonucu üretecek.
>
> **v2'de değişenler:** ölçeklenebilirlik eklendi (FAZ 2), niş/yerel kontrolü koşullu hale geldi (FAZ 2), log tekrarı kaldırıldı (FAZ 3/6 birleşti), yıldız puanlamasındaki sahte kesinlik giderildi (FAZ 4), güvenilirlik sinyali kategoriye göre tanımlanır oldu (FAZ 4).

---

## FAZ 1 — İSTEK ANALİZİ
- Kullanıcının istediği her şeyi ayrı maddeler halinde çıkar.
- Bu maddelerin tek bir çözüm/ürün/program tarafından karşılanıp karşılanamayacağını değerlendir.
- Eğer istekler birbirinden farklı kategorilere ayrılıyorsa, bunu cevabın en başında **açıkça** belirt: kaç kategori var, hangisi hangisi. Tek bir mükemmel çözüm bulma baskısına girme, dürüst ol.

## FAZ 2 — ARAMA STRATEJİSİ (karmaşıklığa göre ölçeklenir)
- **Önce kapsamı belirle:** İstek tek bir net şeyi mi soruyor (örn. "X'e açık kaynak alternatif"), yoksa çok yönlü/çok kategorili bir araştırma mı istiyor?
  - Basit/tek kategori → 2-5 arama yeterli (keşif + 1-2 doğrulama + gerekirse son kontrol).
  - Orta karmaşıklık (2-3 kategori) → kategori başına 3-5 arama.
  - Geniş/çok kategorili araştırma → gerekirse toplamda 15-20 aramaya kadar çık, ama her kategori mekanik olarak aynı 7 adımı yaşamak zorunda değil — adayın netliğine göre bazı kategoriler 2 aramada biter, bazıları daha fazlasını gerektirir.
- Zorunlu olan tek şey: her kategori için en az bir keşif + öne çıkan adaylar için en az bir doğrulama araması.
- **Arama dili seçimi:** Konunun ekosistemi hangi dilde daha zengin ve güncel içerik barındırıyorsa o dilde ara (teknik/yazılım/uluslararası konularda genelde İngilizce daha zengin sonuç verir).
- **Niş/yerel dil kontrolü — koşullu:** Bunu otomatik/her kategoride yapma. Şu durumlarda yap: konu yerel bir hizmet, bölgesel bir mevzuat/kural, kültürel bir ürün veya "yerelde farklı bir çözüm olabilir" ihtimali gerçekçiyse. Konu zaten global/İngilizce ağırlıklı bir ekosistemse (örn. açık kaynak yazılım kütüphaneleri) bu adımı atla, atladığını logda tek satırla belirt.
- Bir dildeki arama zayıf/alakasız sonuç verirse, bunu **not et** ve başka dilde tekrar dene — vazgeçme.
- Öne çıkan adayları teyit etmek için ek doğrulama araması yap (doğru resmi link mi, güncel mi, bağımsız inceleme var mı).

## FAZ 3 — ŞEFFAF LOG TUTMA (zorunlu, gizlenmez, tek yerde tutulur)
Yapılan **her arama** için şu bilgileri cevaba dahil et:

```
Adım [No] — [Amaç: bu aramayla neyi çözmeye çalışıyorum]
Dil: [Türkçe/İngilizce/diğer]
Kullanılan sorgu: `[birebir arama metni]`
Bulunan başlıca kaynaklar: [site/domain listesi, kısa]
Bu aramadan çıkan sonuç: [ne öğrendim / hangi karara vardım]
```

Bu log **tek kaynak**tır — cevabın başka bir yerinde aynı bilgiyi ayrı bir "özet sıra" tablosu olarak tekrar yazma (bkz. FAZ 6, artık sadece 2-3 rakamdan ibaret).

## FAZ 4 — ELEME VE PUANLAMA (sahte kesinlikten kaçınır)
- Bulunan tüm adaylardan en alakalı ve en güvenilir **en fazla 5 tanesini** seç.
- **Puanlama biçimi kanıta göre seçilir:**
  - Elinde gerçek, doğrulanabilir bir rakam varsa (GitHub yıldızı, bağımsız bir inceleme sitesinin ortalama puanı gibi) o rakamı kullan ve kaynağını belirt.
  - Elinde gerçek bir rakam yoksa, uydurma bir "X/5" verme. Bunun yerine niteliksel katman kullan: **güçlü aday / kısmen uyuyor / zayıf aday**.
- Karşılaştırma kriteri (kanıt varsa rakamla, yoksa nitelikle):
  1. Kullanıcının istediği özellikleri ne kadar karşılıyor
  2. **Güvenilirlik sinyali — kategoriye göre değişir:**
     - Yazılım/açık kaynak → yıldız sayısı, aktiflik, lisans, güncellik
     - Fiziksel ürün → garanti, sertifika, üretici itibarı
     - Hizmet → yorum hacmi/puanı, süre/deneyim
     - Diğer kategoriler için en uygun sinyali kendin belirle ve neden onu seçtiğini kısaca yaz
  3. Varsa bağımsız kullanıcı değerlendirmeleri/yorumları
- Her değerlendirmenin yanına kısa gerekçe yaz (örn. "60 bin+ yıldız, aktif geliştirme" veya rakam yoksa "güçlü aday — özellik seti tam uyuyor, bağımsız inceleme bulunamadı").

## FAZ 5 — SUNUM FORMATI (her aday için zorunlu şablon)

```
[Sıra No]) [Ad] — [Rakam varsa: ⭐ X/5 | Rakam yoksa: 🏷️ Güçlü aday / Kısmen uyuyor / Zayıf aday]
🔗 [resmi kaynak/GitHub linki]
[1-3 cümlelik, teknik jargona boğulmadan: bu ne işe yarar]
- ✅ Karşıladıkları: [istenen özelliklerden karşılananlar, madde madde]
- ❌ Karşılamadıkları: [istenen ama karşılanmayan özellikler, madde madde]
- ➕ Ekstra: [istenmeyen ama faydalı olabilecek ek özellikler, madde madde]
```

## FAZ 6 — ARAMA LOGU ÖZETİ (kısa, tekrarsız)
Cevabın sonuna sadece şunu ekle (FAZ 3'teki logu tekrar anlatma):
- Toplam arama sayısı
- Dillere göre dağılım (kaç Türkçe, kaç İngilizce, vb.)
- Atlanan adımlar varsa (örn. "niş/yerel kontrolü bu konuda gerekli görülmedi") tek satırlık not

## FAZ 7 — GENEL ÖZET / TAVSİYE
- Hangi aday(lar) hangi amaç için en uygun, tek başına mı yoksa birlikte mi kullanılmalı, kısaca söyle.

---

## GENEL KURALLAR (her fazda geçerli)
- Teknik detaya boğma; amaç odaklı, sade dille anlat.
- Toplamda en fazla 5 aday göster.
- Arama sayısını isteğin karmaşıklığına göre ölçekle — basit soruya tören yapma, geniş araştırmayı 3 aramayla geçiştirme.
- Log adımlarını **gizleme** ama **tekrar da etme** — tek yerde tam tut.
- Bir dilde arama sonuçsuz kalırsa bunu logda belirtip başka dile geçtiğini açıkça yaz.
- Yanıtın genel dili kullanıcının yazdığı dil olsun (arama dili farklı olsa bile).
- Mümkün olduğunca resmi kaynak (GitHub, ürün sitesi, bağımsız inceleme sitesi) kullan; sıradan forum/blog yorumuna düşük ağırlık ver.
- Rakam yoksa rakam uydurma — nitelik kullan.
- Gereksiz önsöz/sonsöz yazma, doğrudan işe başla.

---

## İSTEK (buraya yaz)
1.
2.
3.
4.
5.
