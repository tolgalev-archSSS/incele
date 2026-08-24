# Kabul

Dışarıda yazılmış bir Node, Plugin ya da Organ dosyasını buraya at.
Hangi tür olduğunu bilmene gerek yok — gövde açılışta (ya da `/kabul
tara` ile anında) tarar, AST üzerinden **koda hiç dokunmadan** türünü
tespit eder, doğru sözleşmeye göre denetler, geçerliyse doğru klasöre
(`nodes/`, `pluginler/`, `organlar/`) kendisi taşır.

Geçersizse dosya burada kalır — sessizce silinmez, sessizce de
kurulmaz. Neyin eksik/yanlış olduğu günlükte ve `/kabul` çıktısında
görünür.

Ayrıntı: `core/kabul.py`, kararlar.md Bölüm 65.
