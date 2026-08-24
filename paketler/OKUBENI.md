# Paketler

`/node paketle <ad>` ile üretilen paylaşılabilir Node paketleri buraya
düşer. Her paketin içinde:

    <ad>.zip
      ├── <ad>.py         Node'un kendisi
      ├── node.yaml       künye: ad, sürüm, açıklama, ağırlık, tarih
      └── KURALLAR.md     Node'un yazıldığı kural metninin kopyası

Kurmak için: dosyayı `nodes/` altına koyup `/node yukle <ad>`, ya da
doğrudan `/node yukle <zip yolu>`.

Kural metni pakette durur çünkü bir Node'un hangi sözleşmeye göre
yazıldığı, Node'un kendisi kadar önemlidir. Kurallar zamanla değişir;
paket kendi döneminin kurallarını yanında taşır. Farklı bir kural
sürümüne göre yazılmış bir paket kurulurken uyarı verilir.
