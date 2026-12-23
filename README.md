# YouTube Otomasyonu — Sıfır Maliyetli İçerik Fabrikası

Konuyu bulur/üretir → senaryoyu yazar → seslendirir → görselleri hazırlar → videoyu kurgular
→ açıklama, hashtag ve kapağı ekler → **senin belirlediğin saatte** YouTube'a zamanlar.
Hepsi GitHub'ın sunucularında çalışır: bilgisayarın kapalıyken de üretim ve yayın devam eder.

Tek bir HTML panel (`docs/index.html`) telefon ve bilgisayardan tüm sistemi yönetmeni sağlar.

---

## Öne çıkanlar

- **İçerik türü seçimi:** Otomatik · Gerçekçi (kanıt + kaynakça zorunlu) · Hayal ürünü (bilim kurgu/fantastik) · Hikâye serisi (önceki bölümleri hatırlar, kaldığı yerden devam eder).
- **Hikâye devamlılığı:** Karakterler, dünya kuralları, bölüm özetleri ve kapanış kancaları `state/stories.json` dosyasında tutulur; sonraki bölüm bunları otomatik alır. Sen sadece istersen yönlendirme yazarsın.
- **Trend motoru:** Google Trends TR, Google Haberler TR ve Wikipedia'dan ücretsiz, anahtarsız sinyaller çekilir; konu her zaman güncel trendlere göre seçilebilir.
- **İnsanımsı anlatım:** Senaryo istemleri YouTuber tarzı halk diliyle (kısa vurucu cümleler, "sen" hitabı, retorik sorular) yazdırır; edge-tts cümle cümle hafif ton/hız varyasyonuyla seslendirir, EQ/kompresör zinciri kuru TTS hissini kırar.
- **Otomatik açıklama ve hashtag:** Video altına kısa ve açıklayıcı metin, trend hashtag'leri, uzun videolara bölüm zaman damgaları; gerçekçi modda **Kanıtlar + Kaynakça**, hayal ürününde **kurgu notu**.
- **Bulut:** Durum dosyaları repoda (`state/`), üretilen video + kapak + senaryo ayrıca Google Drive'a yedeklenir.
- **Kontrol paneli:** GitHub Pages üzerinde tek dosyalık, sunucusuz panel — Üret, Kuyruk, Trendler, Hikâyeler, Geçmiş, Ayarlar sekmeleri.

---

## Maliyet: 0 ₺

| Bileşen | Çözüm | Ücret |
|---|---|---|
| Çalıştırma | GitHub Actions | 0 ₺ (public repoda sınırsız, private repoda 2000 dk/ay) |
| Senaryo | Gemini API ücretsiz katman (OpenRouter ücretsiz modeli yedek) | 0 ₺ |
| Seslendirme | edge-tts (Microsoft nöral Türkçe sesler, anahtar gerekmez) | 0 ₺ |
| AI görsel | Pollinations (anahtarsız; ücretsiz katman: ağ başına 45 sn'de 1 görsel, istekler sıraya sokulur. Opsiyonel ücretsiz `POLLINATIONS_API_KEY` ile bekleme kalkar) | 0 ₺ |
| Stok video | Pexels | 0 ₺ |
| Müzik | ffmpeg ile sentez / `assets/music/` | 0 ₺ |
| Araştırma / kaynak | Wikipedia API (anahtarsız) | 0 ₺ |
| Trendler | Google Trends RSS, Google Haberler RSS, Wikipedia pageviews (anahtarsız) | 0 ₺ |
| Kurgu | ffmpeg | 0 ₺ |
| Yayın | YouTube Data API v3 (`publishAt` ile zamanlama) | 0 ₺ (günlük 10.000 birim kota) |
| Bulut | GitHub deposu + Google Drive (`drive.file`) | 0 ₺ |
| Panel | GitHub Pages | 0 ₺ |

Kredi kartı, abonelik, deneme süresi yok. Tek gereken ücretsiz hesaplar.

---

## Ne üretiyor?

- **Haftada 7 Shorts** (dikey 1080×1920, ~45–55 sn) — her gün 18:30 (İstanbul) yayını
- **Haftada 2 uzun video** (yatay 1920×1080, ~5–7 dk) — Çarşamba ve Cumartesi 20:00 yayını

> **Süre notu:** Pollinations ücretsiz katmanı ağ başına 45 saniyede 1 AI görsel verdiği için
> istekler 50 saniye arayla sıraya sokulur; yoğun anlarda 503 dönerse kota penceresi beklenip
> yeniden denenir. Bu yüzden bir Shorts ~8–15 dakikada, uzun video ~20–40 dakikada tamamlanır.
> Bu tamamen normaldir; video yine yayın saatine zamanlanır (zaman aşımları: Shorts 45 dk, uzun 90 dk).
- Görsel tarz her sahnede değişir: AI görsel (Ken Burns zoom), stok video, büyük yazı kartı
- Türkçe altyazı videonun içine gömülür; sol üstte küçük etiket çıkar (gerçekçide sahne kaynak etiketi, hayal ürününde ilk sahnede "Hayal ürünü — kurgu", hikâyede "Hikâye • Seri — Bölüm N")
- Seslendirme uzunluğu otomatik denetlenir: taslak hedefin dışında kalırsa LLM'den genişletme/sıkıştırma yapması istenir (Shorts ~45–55 sn, uzun video ~5–7 dk)
- Kapak görseli otomatik üretilir
- Uzun videolara bölüm zaman damgaları eklenir
- Açıklama + trend hashtag'leri + etiketler otomatik yazılır

Yayın saati **YouTube'un `publishAt` özelliğiyle** yapılır: video birkaç saat önce
`private` olarak yüklenir, YouTube belirlenen saniyede herkese açar. Yani bilgisayarın
kapalı olması ya da GitHub'ın o an çalışmıyor olması hiçbir şeyi değiştirmez.

---

## İçerik türleri

| Tür | Ne yapar? | Videoda | Açıklamada |
|---|---|---|---|
| `auto` (Otomatik) | Her üretimde zar atılır: `trends.scifi_chance` (varsayılan 0.25) oranında hayal ürünü, geri kalanı gerçekçi | Türüne göre | Türüne göre |
| `realistic` (Gerçekçi) | Konuyla ilgili Wikipedia'dan ön araştırma yapılır; LLM her önemli iddia için kanıt + kaynak üretir, adresler doğrulanır, ulaşılamayanlar atılır | İlgili sahnede kaynak etiketi (`Kaynak: …`) | `Kanıtlar:` listesi + `Kaynakça:` bağlantıları |
| `fiction` (Hayal ürünü) | Bilim kurgu, fantastik, "ya olsaydı" senaryosu; kaynak aranmaz | İlk sahnede `Hayal ürünü — kurgu` etiketi | Kurgu notu (`upload.fiction_disclaimer`) |
| `story` (Hikâye serisi) | Serinin önceki bölüm özetleri, kapanış kancası, karakterleri ve dünya kuralları modele verilir; bölüm kaldığı yerden devam eder | `Hikâye • <Seri> — Bölüm N` etiketi | Seri adı + bölüm bilgisi + kurgu notu |

**Gerçekçi modda kaynak garantisi:** `content.min_sources` / `max_sources` ile kaynak
sayısı hedeflenir. Başlığı konuyla örtüşmeyen Wikipedia maddeleri ve konudan söz etmeyen
adresler kaynakçaya alınmaz; seçilen konuya kaynak çıkmazsa en çok 4 farklı konu denenir (son 14 günde işlenen ana konu yeniden seçilmez).
Yine de yeterli kaynak bulunamazsa video üretilir (`content.require_min_sources: true` yaparsan
YouTube'a yüklenmez); izleyiciye
kaynak durumu açıkça yazılır (uydurma kaynak listelenmez). Son sahnede kaynak etiketi
boş kalırsa `Kanıt ve kaynakça açıklamada` etiketi gösterilir.

**Hikâye serisi nasıl devam eder?**

1. İlk bölüm `story_series = new` (panelde **➕ Yeni seri başlat**) ile üretilir. Konu alanına yazdığın fikir serinin öncülü olur (boş bırakılırsa trendlerden bir fikir seçilir).
2. Yükleme başarılı olunca bölüm `state/stories.json` dosyasına eklenir: başlık, özet, kapanış kancası, süreklilik notları, yeni karakterler, yeni dünya kuralları.
3. Sonraki üretimde `story_series` boş bırakılırsa **en son güncellenen seri** otomatik seçilir; panelde istersen başka bir seriyi seçebilir veya **Yönlendirme** yazabilirsin ("Bu bölümde kapının sırrı çözülsün").
4. Başlık `Seri • Bölüm N: Başlık` (seri adı bölüm başlığında zaten geçiyorsa `Başlık • Bölüm N`) biçiminde otomatik kurulur. Test (`dry_run`) üretimleri hikâye hafızasını değiştirmez.

---

## Kurulum (yaklaşık 20–25 dakika, tek seferlik)

### 1. Projeyi GitHub'a koy

```bash
cd youtube-otomasyon
git init
git add .
git commit -m "ilk kurulum"
gh repo create youtube-otomasyon --public --source=. --push
```

> **Public** repo önerilir: GitHub Pages ücretsizdir ve Actions dakikaları sınırsızdır.
> Private repoda Pages ücretli plan ister ve ayda 2000 Actions dakikası sınırı vardır.
> (Kodunda ve `state/` dosyalarında gizli bilgi tutulmaz; tüm anahtarlar GitHub secret'larındadır.)

### 2. Gemini API anahtarı (ücretsiz)

1. https://aistudio.google.com/apikey adresine git
2. **Create API key** → kopyala
3. GitHub'da: **Settings → Secrets and variables → Actions → New repository secret**
   - İsim: `GEMINI_API_KEY`, değer: aldığın anahtar
4. İstersen yedek olarak `OPENROUTER_API_KEY` da ekleyebilirsin (Gemini hata verirse kullanılır).

### 3. Pixabay API anahtarı (ücretsiz, opsiyonel ama önerilir)

1. https://pixabay.com adresinde ücretsiz hesap aç, sonra https://pixabay.com/api/docs/ sayfasını aç; anahtarın orada yazar
2. Anahtarı kopyala → GitHub secret: `PIXABAY_API_KEY`

Pexels yeni anahtar vermeyi durdurdu; eski anahtarın varsa `PEXELS_API_KEY` ile o da kullanılır.

Bu yoksa stok videolar atlanır, her sahne AI görsel / yazı kartı olur.

### 4. YouTube + Google Drive izni (en önemli adım)

1. https://console.cloud.google.com adresinde yeni bir proje aç.
2. **APIs & Services → Library**:
   - "YouTube Data API v3" ara → **Enable**
   - "Google Drive API" ara → **Enable** (Drive yedeği için; istemezsen yedek sessizce atlanır)
3. **APIs & Services → OAuth consent screen**:
   - User Type: **External**
   - App name, e-posta doldur, kaydet
   - **Publishing status → "In production" yap.** ("Testing" modunda yenileme belirteci 7 gün sonra ölür; "In production"da süresiz geçerli kalır. Uyarı ekranında "Advanced → Go to app" ile geçersin.)
4. **APIs & Services → Credentials → Create Credentials → OAuth client ID**:
   - Application type: **Desktop app**
   - Oluştur → **Download JSON** → dosyayı `client_secret.json` olarak proje klasörüne koy.
5. Kendi bilgisayarında bir kez çalıştır:

```bash
pip install -r requirements.txt
python scripts/setup_youtube_auth.py --client-secret client_secret.json
```

Tarayıcı açılır, Google hesabınla giriş yaparsın ve hem YouTube yükleme hem Drive yedeği
izni verilir. Sonunda 3 değeri (`YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`,
`YOUTUBE_REFRESH_TOKEN`) `gh` CLI ile **GitHub deposuna otomatik yükler** (gh kurulu ve
giriş yapılmışsa; depo `git origin`'den bulunur, gerekirse `--repo KULLANICI/youtube-otomasyon` ekle).

Otomatik yükleme olmazsa (`--no-github` ya da gh yok) değerleri GitHub'da
**Settings → Secrets and variables → Actions → New repository secret** bölümünden elle ekle:

| Secret adı | Değer |
|---|---|
| `YOUTUBE_CLIENT_ID` | ekrandaki `client_id` |
| `YOUTUBE_CLIENT_SECRET` | ekrandaki `client_secret` |
| `YOUTUBE_REFRESH_TOKEN` | ekrandaki `refresh_token` |

> `client_secret.json`, `.env.youtube`, `token.json` `.gitignore`'da — asla commit edilmez.

### 5. Secret ve değişken özeti

| Ad | Tür | Zorunlu mu? | Ne için? |
|---|---|---|---|
| `GEMINI_API_KEY` | Secret | Evet (veya OpenRouter) | Senaryo, konu seçimi, araştırma özeti |
| `OPENROUTER_API_KEY` | Secret | Hayır | Gemini yedek LLM |
| `PIXABAY_API_KEY` | Secret | Hayır (önerilir) | Stok videolar |
| `PEXELS_API_KEY` | Secret | Hayır | Stok videolar (eski anahtarı olanlar) |
| `POLLINATIONS_API_KEY` | Secret | Hayır | `https://enter.pollinations.ai` üzerinden ücretsiz alınabilen Pollinations anahtarı. Eklenirse anonim 45 sn/görsel kotası ve beklemesi kalkar; AI görseller çok daha hızlı gelir |
| `YOUTUBE_CLIENT_ID` | Secret | Evet | YouTube yükleme + Drive |
| `YOUTUBE_CLIENT_SECRET` | Secret | Evet | YouTube yükleme + Drive |
| `YOUTUBE_REFRESH_TOKEN` | Secret | Evet | YouTube yükleme + Drive |
| `GDRIVE_FOLDER_ID` | Variable (`vars`) | Hayır | Çoğu kullanıcı **boş bırakmalı**: boşken `storage.drive_folder` adlı klasör (varsayılan `YouTube Otomasyon Arşivi`) Drive'da otomatik bulunur/oluşturulur. `drive.file` izni yalnızca uygulamanın oluşturduğu dosya/klasörlere eriştiği için elle oluşturulmuş bir klasörün kimliğini yazmak işe yaramayabilir |

### 6. Kontrol panelini aç (GitHub Pages)

GitHub'da **Settings → Pages → Build and deployment**:
- Source: **Deploy from a branch**
- Branch: **main**, klasör: **/docs** → **Save**

Ya da komutla:

```bash
gh api -X POST repos/KULLANICI/youtube-otomasyon/pages \
  -f "source[branch]=main" -f "source[path]=/docs"
```

Bir iki dakika içinde panel şu adreste açılır:
`https://KULLANICI.github.io/youtube-otomasyon/`

Telefonda da aynı adresi açabilir, ana ekrana kısayol ekleyebilirsin.

**Panel için GitHub token'ı (fine-grained PAT):**
1. https://github.com/settings/personal-access-tokens/new
2. Token name: örn. `youtube-panel` · Expiration: istediğin süre
3. **Repository access → Only select repositories** → `youtube-otomasyon`
4. **Permissions**:
   - **Contents: Read and write** (kuyruk, ayarlar, durum dosyalarını okuyup yazmak için)
   - **Actions: Read and write** (üretim başlatmak ve çalışma durumunu izlemek için)
   - **Metadata: Read** (zorunlu, otomatik gelir)
5. Oluştur, token'ı kopyala → panelde **Ayarlar → GitHub bağlantısı** alanına yapıştır → **Kaydet ve Bağlan**.

Token yalnızca girdiğin tarayıcının `localStorage`'ında saklanır ve sadece `api.github.com`'a gönderilir.
Paylaşılan bir bilgisayarda işin bitince **Bağlantıyı kes** ile silebilirsin.

### 7. Kanal ayarlarını düzenle

Panelde **Ayarlar → Kanal ve yayın ayarları** formunu kullanabilirsin (değişiklikler `config.yaml` dosyasına commit edilir, yorumlar korunur). Elle de düzenlenebilir:

```yaml
channel:
  name: "Kanalın Adı"
  voice: "tr-TR-EmelNeural"   # veya tr-TR-AhmetNeural
  pitch: "+0Hz"
  voice_rate_short: "+8%"
  voice_rate_long: "+0%"

content:
  type: "auto"                # auto | realistic | fiction | story
  min_sources: 2
  max_sources: 5

schedule:
  shorts:
    publish_at: "18:30"       # İstanbul saati
  long:
    days: [wed, sat]
    publish_at: "20:00"

trends:
  prefer_over_queue: true     # önce güncel trendler, sonra topics.yaml kuyruğu
  scifi_chance: 0.25
```

---

## Kontrol paneli (telefon + bilgisayar)

`docs/index.html` tek dosyalık bir uygulamadır; GitHub REST API'siyle doğrudan depoyla konuşur.

| Sekme | Ne yapar? |
|---|---|
| ⚡ **Üret** | Video türü (Shorts / Uzun), içerik türü (Otomatik / Gerçekçi / Hayal ürünü / Hikâye serisi), konu veya hikâye yönlendirmesi, "test modu" seçilir; **Şimdi Üret** ile GitHub Actions başlatılır. Çalışma durumu sayfa içinde canlı izlenir (sırada / üretiliyor / tamamlandı / başarısız), sayfa yenilense bile takip sürer. |
| 📋 **Kuyruk** | `topics.yaml` konu listesi: ekle, sil, sırala; liste olarak kaydet ya da ham YAML düzenle. Daha önce kullanılmış konular işaretlenir. |
| 📈 **Trendler** | `state/trends.json` içindeki güncel sinyaller (Google Trends / Haberler / Wikipedia); kaynağa göre filtrele, **Kullan** ile konuyu üretim formuna taşı. **Şimdi Güncelle** trend workflow'unu başlatır. |
| 📖 **Hikâyeler** | Kayıtlı seriler, karakterler, dünya kuralları ve bölümler (özet + kapanış kancası). **Seriyi devam ettir** bir sonraki bölümü forma taşır; **Yeni seri başlat** yeni hikâye açar. |
| 🕘 **Geçmiş** | Üretilen videolar: YouTube ve Drive bağlantıları, tür/kaynak/bölüm rozetleri, **Senaryo & açıklama** görüntüleyicisi (açıklama, kanıtlar, kaynakça, sahneler, hikâye bilgisi). |
| ⚙️ **Ayarlar** | GitHub bağlantısı, kanal/ses/yayın/içerik/trend/bulut ayarları; gelişmiş bölümde `config.yaml`'ın ham hali. |

> **Not:** Panel yalnızca `config.yaml`, `topics.yaml` ve `state/` dosyalarıyla çalışır; workflow dosyalarını değiştirmez.
> Üretim cron'ları sabittir (aşağıdaki tabloya bak). Yayın **saatini** panelden değiştirmek yeterlidir.

---

## Zamanlama

| İş | Cron (UTC) | İstanbul | Ne yapar |
|---|---|---|---|
| Shorts üretimi | `17 0,4,8,12 * * *` | Her gün 03:17 (yedek 07:17, 11:17, 15:17) | Günün Shorts'unu üretir, `schedule.shorts.publish_at` saatine zamanlar |
| Uzun video üretimi | `17 1,5,9,13 * * 3,6` | Çarşamba & Cumartesi 04:17 (yedek 08:17, 12:17, 16:17) | Haftanın uzun videosunu üretir, `schedule.long.publish_at` saatine zamanlar |
| Trend güncelleme | `0 6,10,14,18 * * *` | 09:00, 13:00, 17:00, 21:00 | Trendleri çeker, `state/trends.json` dosyasına yazar |

- Cron saati UTC'dir. GitHub cron'ları gecikebilir veya hiç çalışmayabilir; bu yüzden yedek saatler vardır. O günün videosu zaten yüklüyse ya da yayına yetişecek süre kalmadıysa yedek iş hiçbir şey üretmeden biter. Elle **Şimdi Üret** bu kontrole takılmaz.
- `publish_at` üretim saatinden sonra olmalı (Shorts için 03:17'den, uzun video için 04:17'den sonra). Varsayılanlar 18:30 ve 20:00'dır.
- Cron zamanlayıcısı günü gelmemişse otomatik çalışma atlanır (`schedule.*.days`).
- Elle **Şimdi Üret** dediğinde gün kontrolü atlanır: bugünün `publish_at` saatine en az 15 dakika varsa bugüne, yoksa yarına zamanlanır.
- Üretim cron'larını değiştirmek istersen `.github/workflows/short.yml` ve `long.yml` dosyalarındaki `cron` satırını düzenle (yayın anından en az 2–3 saat önce çalışacak şekilde).

---

## Test etmek

**Panelden:** Üret sekmesinde **test modu** kutusunu işaretleyip **Şimdi Üret**'e bas. Video üretilir, YouTube'a yüklenmez, hikâye hafızası değişmez. Sonuç loglarda ve Actions artifact'ında (`script.json`, `thumb.jpg`) görünür.

**GitHub'dan:** **Actions → Shorts Üretimi (veya Uzun Video Üretimi) → Run workflow**:

| Girdi | Açıklama |
|---|---|
| `topic` | Boş = otomatik/trend. Hikâyede: mevcut seride yönlendirme, yeni seride başlangıç öncülü |
| `content_type` | `auto` · `realistic` · `fiction` · `story` |
| `story_series` | Boş = en son seri · `new` = yeni seri · ya da seri kimliği (ör. `gece-treni`) |
| `directive` | Hikâye bölümü için yönlendirme (opsiyonel) |
| `dry_run` | `true` = sadece üret, yükleme yapma |

**Yerel test:**

```bash
python scripts/check_setup.py
python -m src.main --type short --dry-run --force --topic "Deneme konusu"
python -m src.main --type short --dry-run --force --content-type realistic --topic "Kara delik nedir?"
python -m src.main --type short --dry-run --force --content-type story --series new --topic "Haritada olmayan şehre giden gece treni"
python -m src.trends --out state/trends.json
python scripts/smoke_test.py
python -m pytest -q tests   # kaynakça kuralları (ağ ve anahtar gerekmez)
```

Ortam değişkenleriyle de yönlendirilebilir: `TOPIC_OVERRIDE`, `CONTENT_TYPE`, `STORY_SERIES`, `STORY_DIRECTIVE`.

---

## Dosya yapısı

```
youtube-otomasyon/
├─ config.yaml                  # kanal, içerik türü, hikâye, trend, zamanlama, bulut ayarları
├─ topics.yaml                  # konu kuyruğu (panelden düzenlenebilir)
├─ docs/
│  └─ index.html                # telefon + bilgisayar kontrol paneli (GitHub Pages)
├─ state/                       # otomatik commit edilen bulut durumu
│  ├─ history.json              # üretilen videolar + kullanılan konular
│  ├─ trends.json               # son trend sinyalleri
│  ├─ stories.json              # hikâye serileri, bölümler, karakterler (ilk hikâyede oluşur)
│  └─ archive/                  # son 200 üretimin senaryo + açıklama + kaynak paketi
├─ src/
│  ├─ main.py                   # orkestratör (mod, hikâye, araştırma, arşiv, Drive, geçmiş)
│  ├─ llm.py                    # senaryo + konu seçimi + mod/hikâye istemleri (Gemini / OpenRouter)
│  ├─ trends.py                 # ücretsiz trend kaynakları (Google Trends/Haberler RSS, Wikipedia)
│  ├─ sources.py                # Wikipedia ön araştırması + kaynak adresi doğrulama
│  ├─ story.py                  # hikâye serisi hafızası (state/stories.json)
│  ├─ storage.py                # Google Drive yedeklemesi (MP4 + kapak + senaryo)
│  ├─ tts.py                    # seslendirme (edge-tts, cümle bazlı insansı varyasyon)
│  ├─ audiofx.py                # EQ / kompresör / oda sesi zinciri
│  ├─ visuals.py                # AI görsel, stok video, yazı kartı
│  ├─ assemble.py               # ffmpeg montaj
│  ├─ subtitles.py              # ASS altyazı + sahne etiketleri
│  ├─ music.py                  # müzik yatağı
│  ├─ thumbnail.py              # kapak
│  ├─ upload.py                 # başlık/açıklama/etiket + YouTube zamanlanmış yükleme
│  ├─ state.py                  # geçmiş ve konu kuyruğu yönetimi
│  ├─ fonts.py                  # yazı tipi bulma
│  └─ config.py                 # ayar/ortam/yayın zamanı yardımcıları
├─ scripts/
│  ├─ setup_youtube_auth.py     # bir kez: YouTube + Drive refresh token üretir
│  ├─ check_setup.py            # kurulum doğrulama
│  └─ smoke_test.py             # yerel video üretim duman testi
├─ assets/
│  ├─ music/                    # telifsiz parçalar (opsiyonel)
│  └─ fonts/                    # kendi .ttf dosyaların (opsiyonel)
└─ .github/workflows/
   ├─ short.yml                 # günlük Shorts
   ├─ long.yml                  # haftalık uzun video
   └─ trends.yml                # trend güncelleme
```

---

## Sorun giderme

| Belirti | Çözüm |
|---|---|
| `Zorunlu ortam değişkeni eksik` | GitHub secret adını kontrol et (büyük/küçük harf duyarlı) |
| Panelde `401` | Token geçersiz/süresi dolmuş → yeni fine-grained PAT oluştur, Ayarlar'a gir |
| Panelde `403` | Token izinleri eksik: Contents R/W + Actions R/W + Metadata Read |
| Panelde `404` (dosya) | Dal adı (`main`) yanlış ya da depo adı hatalı; Ayarlar'dan kontrol et |
| Panelde `409` | Dosyayı başka bir yerde değiştirmişsin; **Yeniden Yükle** deyip tekrar dene |
| "Çalışma listede görünmedi" | Token'da **Actions: Read and write** yok ya da Actions kapalı |
| `invalid_grant` / token hatası | `setup_youtube_auth.py`'yi tekrar çalıştır; OAuth ekranı "In production" mı bak |
| Drive yedeği yok | Google Drive API etkin mi, token `drive.file` izniyle mi alındı? Eksikse üretim devam eder, sadece yedek atlanır |
| `quotaExceeded` | YouTube günlük 10.000 birim kotası; yükleme ~1600 birim. Haftalık 9 video sınırın altındadır; gereksiz tekrar yükleme yapma |
| Gerçekçi modda kaynak az | Konu çok niş olabilir; genel bir başlık dene veya `content.min_sources` değerini düşür |
| Hikâye yanlış seriden devam ediyor | `story.active_series` alanına istediğin seri kimliğini yaz ya da panelde doğru seriyi seç |
| AI görseller yavaş geliyor | Normal: ücretsiz katman ağ başına 45 sn'de 1 görsel. İstekler `visuals.ai_min_interval_seconds` (varsayılan 50 sn) aralıkla sıraya sokulur; 402/503'te `Retry-After` kadar beklenip yeniden denenir (`ai_max_attempts: 5`). Yoğun saatlerde bir görsel 2-3 denemede (~2-3 dk) gelebilir. Hızlandırmak için ücretsiz `POLLINATIONS_API_KEY` ekle |
| AI görsel gelmiyor | Pollinations yoğun olabilir; 5 deneme sonrası sahne stok videoya (Pexels anahtarı varsa) ya da yazı kartına düşer, üretim aksamaz. Kalıcı çözüm: ücretsiz Pexels anahtarı eklemek (stok video + yedek) |
| Pexels sonuç yok | `stock_query` çok özel olabilir; otomatik AI görsele düşer |
| Uzun video hedef süreden kısa/uzun | Sistem seslendirme kelime sayısını hedefe çeker (Shorts 84–114, uzun 580–800 kelime); yine saparsa logdaki "Seslendirme hâlâ hedef aralığın dışında" uyarısına bak |
| Altyazı yok | `subtitles.enabled: true` olmalı; yerelde ffmpeg + DejaVu yazı tipi gerekir |
| Actions dakikası bitiyor | Repoyu public yap → sınırsız ücretsiz dakika |
| Panel eski veriyi gösteriyor | Sağ üstteki ↻ yenile ya da sayfayı yenile (veriler 45 sn önbelleklenir) |

---

## Para kazanmaya giden yol (dürüst not)

Bu sistem **üretimi** bedava yapar; **izlenmeyi** garanti etmez. YouTube ortaklık
programı için:

- **1.000 abone + son 12 ayda 4.000 saat izlenme** (reklam geliri), veya
- **1.000 abone + son 90 günde 10 milyon Shorts görüntülemesi**

Uzun videolar asıl reklam gelirini getirir; Shorts abone/keşif için çalışır.
Tutarlılık (her gün aynı saatte) en önemli faktördür. İçerikleri yayınlamadan
önce gözden geçirmen, başlıkların ve konuların gerçekten ilgi çekici olmasını
sağlaman gerekir. Sistem sadece işçiliği sıfırlar.
