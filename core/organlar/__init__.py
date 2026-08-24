"""
Organlar — sürekli dinleyen girdi kaynakları (Bölüm 17.3).

Bunlar slot'a değil GİRDİ KAPISINA bağlanır: ortada bir istek yokken
sinyal üretirler, yani bir turu kendileri başlatabilmelidir.

Sözleşme `core/girdi.GirdiOrgani`'dir. Bağımlılıkları isteğe bağlıdır
ve içe aktarma çalışma anına bırakılır — kurulu değilse gövde yine
açılır, yalnızca o organ başlamaz.
"""
