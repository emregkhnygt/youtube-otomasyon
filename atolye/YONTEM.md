# Uzun video yöntemi ("Voyager gibi")

Örnek: `senaryolar/uzaydaki-turkce-ses/senaryo.json`. Yeni video bu örneğin ayarında olmalı; olmuyorsa yayınlama.

## 1. Konu: gizli insani ayrıntı
- Büyük konuyu değil, içindeki küçük ve şaşırtıcı ayrıntıyı ara. "Voyager" konu değildir; "uzaydaki Türkçe sesi bir Türk söylemiyor" konudur.
- En az 5 aday çıkar, şunlara göre ele: tek cümlede "yok artık" dedirtiyor mu; izlenecek bir insan var mı; Türkiye'ye veya
  gündelik hayata değiyor mu; bugüne bağlanıyor mu; en az iki bağımsız kaynakla doğrulanıyor mu; gerçek arşiv görüntüsü bulunur mu.
- Savaş, afet, ölüm, siyaset, din, sağlık öğüdü ve yaşayan özel kişiler yok. `state/history.json` ve `senaryolar/` içindeki konular tekrar edilmez.

## 2. Bilgi
- Metindeki her rakam, tarih, isim ve alıntı için açılıp okunmuş kaynak. Kritik olanlara ikinci kaynak. Emin olunmayan cümle yazılmaz.
- "tek, ilk, hiç, bütün" gibi kesin sözler yalnız kaynak öyle diyorsa.

## 3. Yazım (550-700 kelime, 8 sahne)
- İlk cümle şaşırtıcı gerçek. İlk sahne üç soru açar, cevap sondadır.
- Tek insan, tek zincir: her sahne öncekinin sonucuyla başlar, merakla biter. Ortada beklenmedik ikinci sır.
- Konuşma dili, kısa cümle, "sen". Rakam en çok sahne başına 2. Plaza dili, dolgu, öğüt, "abone ol" yok.
- Final dürüst cevabı verir ve ilk sahnedeki cümleye geri döner.

## 4. Görüntü
- Önce gerçek arşiv: NASA, Wikimedia Commons (yalnız kamu malı, CC0, CC BY; lisansı dosya sayfasından doğrula, CC BY ise atıf yaz).
  1920x1080'e hazırlanıp senaryonun yanına konur, planda `"file"` ile gösterilir. Depoya `git add -f` ile eklenir (.gitignore jpg'yi atlar).
- Ünlülerin fotoğrafı indirilmez ve videoya konmaz.
- Stok (Pixabay) sorgusu iki somut İngilizce isim: "ocean waves", "istanbul bosphorus". Dönemi olan nesnede (telefon, araba, mikrofon) stok
  kullanma, dönemin fotoğrafını koy. Mecaz için de stok kullanma ("şişe" -> çöp şişesi çıktı).
- Her planın `cue` alanı seslendirmede aynen geçen 1-3 kelimedir. Sahne başına 5-6 plan, video boyunca 3-4 kart.

## 5. Üretim
1. `atolye/uzun-video` dalından başla, `origin/main`i birleştir. Senaryoyu `senaryolar/<konu>/` altına yaz, yolunu `senaryolar/SIRADAKI`ye koy.
2. `deneme/uzun-<konu>` dalına gönder: "Deneme Üretimi" videoyu yapar (Fenrir), `deneme-long` çıktısını indir. Kanala bir şey yüklenmez.
3. Günlükte "Anlatıcı Fenrir" yoksa ses kotası dolmuştur (Türkiye saatiyle yaklaşık 11:00'de yenilenir); ertesi gün yeniden üret.

## 6. Kontrol (atlanmaz)
- 5 saniyede bir kareden tabaka çıkar ve tek tek bak: görüntü o an söylenenle ilgili mi, dönemine uygun mu, altyazı üst üste mi?
- Kusurlu yeri `python -m atolye.parca_degistir` ile değiştir (ses aynı kalır), kesim noktalarını yeniden kontrol et.
- Metni son kez kaynaklarla karşılaştır.

## 7. Yayın
- `yayin/<konu>` dalında `yayin/plan.json`, `yayin/uzun.mp4` (95 MB altı), `.json`, `.jpg` -> "Tek Film Yükleme" zamanlar.
- Açıklamada kaynaklar, görsel atıfları ve "Seslendirme yapay zekâ ile üretilmiştir." cümlesi bulunur.
- Günlükte `YUKLENDI ... private <yayın saati>` satırını gör. `uploadLimitExceeded` ise birkaç saat sonra boş commit ile yeniden dene.
