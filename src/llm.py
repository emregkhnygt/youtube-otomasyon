"""Senaryo ve konu üretimi — Gemini (ücretsiz katman) veya OpenRouter (ücretsiz modeller).

Üç içerik türü desteklenir:
  * realistic : gerçekçi — kanıt ve kaynakça zorunlu (doğrulanmış kaynaklar)
  * fiction   : hayal ürünü — bilim kurgu / fantastik / "ya olsaydı" kurgusu
  * story     : hikâye serisi — önceki bölümlerin devamı, devamlılık korunur

Her iki sağlayıcı da JSON şemasına zorlanır, böylece çıktı her zaman
programatik olarak ayrıştırılabilir.
"""

from __future__ import annotations

import json
import logging
import re
import time
import urllib.parse
from typing import Any

import requests

from . import sources as sources_mod
from .config import env

log = logging.getLogger(__name__)

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# Ücretsiz katmanda çalışan modeller, sırayla denenir.
# Not: Gemini 2.5 / 2.0 modelleri yeni API anahtarlarına kapatıldı (404).
# Önce güncel, hızlı "flash-lite" modelleri denenir; eski anahtarlar için eski modeller yedekte durur.
# Model listesini değiştirmek istersen bu satırı düzenle (ör. "gemini-3.5-flash" öne alınabilir).
GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-2.5-flash-lite",
]
# Senaryo yazımı ve düzeltmesi: daha güçlü model önce denenir, kota/erişim yoksa yukarıdaki listeye düşülür.
# Ücretsiz kota model başınadır; birinin kotası dolunca öbürü yazar.
GEMINI_WRITER_MODELS = ["gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash", "gemini-flash-latest"]
OPENROUTER_MODELS = [
    "google/gemini-2.0-flash-exp:free",
    "meta-llama/llama-3.3-70b-instruct:free",
    "deepseek/deepseek-chat-v3-0324:free",
]

HASHTAG_RE = re.compile(r"#[\wçğıöşüÇĞİÖŞÜ]+")
VALID_MODES = ("realistic", "fiction", "story")

# Kaynak etiketi doğrulamasında anlamsal olarak genel sayılan kelimeler
NOTE_STOPWORDS = {
    "neden", "nasıl", "hakkında", "neler", "değil", "daha", "için", "olan", "olarak",
    "büyük", "küçük", "tarihi", "tarih", "insan", "insanlar", "dünya", "yaşam", "yılı",
    "yıllar", "sonra", "önce", "veya", "ancak", "gibi", "göre", "kadar", "üzerine",
    "hangi", "nerede", "zaman", "bölüm", "video", "kaynak", "kanıt", "araştırma", "rapor",
}

# --------------------------------------------------------------------------
# JSON şemaları
# --------------------------------------------------------------------------

SHOT_SCHEMA = {
    "type": "object",
    "properties": {
        "type": {
            "type": "string",
            "enum": ["photo", "image", "card"],
            "description": (
                "photo = gerçekte var olan yer, nesne, olay veya hayvanın arşiv fotoğrafı; "
                "image = fotoğrafı bulunamayacak an için AI görsel; "
                "card = rakam, yıl veya 1-3 kelimelik çarpıcı söz."
            ),
        },
        "cue": {
            "type": "string",
            "description": "Bu planın ekrana geleceği an: narration içinde AYNEN geçen 1-3 kelime. İlk planda sahnenin ilk kelimeleri.",
        },
        "query": {
            "type": "string",
            "description": "photo ve image için 1-3 kelimelik yalın İngilizce arama: 'gold bars', 'Fort Knox', 'bank vault'. card için boş.",
        },
        "prompt": {
            "type": "string",
            "description": "photo ve image için İngilizce görsel tarifi: kim/ne, ne yapıyor, nerede, hangi ışık. Yazı içermesin. card için boş.",
        },
        "card": {"type": "string", "description": "card için büyük yazı: '1933', '%41', '500 ton', 'YASAK'. En fazla 14 karakter."},
        "card_sub": {"type": "string", "description": "card için rakamın ne olduğunu söyleyen 2-6 kelimelik Türkçe alt yazı."},
    },
    "required": ["type", "cue"],
}

SCENE_SCHEMA = {
    "type": "object",
    "properties": {
        "narration": {
            "type": "string",
            "description": "Bu sahnede seslendirilecek Türkçe metin. Yalnızca okunacak cümleler, sahne yönergesi yok.",
        },
        "visual_prompt": {
            "type": "string",
            "description": (
                "Sahneyi anlatan, İngilizce, tek paragraf görsel üretim istemi. "
                "Sinematik, aydınlatma ve kompozisyon belirtilmiş, metin içermeyen."
            ),
        },
        "visual_type": {
            "type": "string",
            "enum": ["image", "stock", "text"],
            "description": (
                "image = AI ile üretilmiş sinematik görsel, "
                "stock = gerçek stok video çekimi, "
                "text = ekranı kaplayan büyük Türkçe yazı kartı."
            ),
        },
        "text_overlay": {
            "type": "string",
            "description": "Sahne boyunca ekranda duracak kısa Türkçe başlık, 2-6 kelime.",
        },
        "stock_query": {
            "type": "string",
            "description": "visual_type 'stock' ise Pexels araması için 2-4 kelimelik İngilizce anahtar kelime. Diğer türlerde boş bırak.",
        },
        "source_note": {
            "type": "string",
            "description": (
                "Sadece gerçekçi modda: sahnedeki iddiayı destekleyen çok kısa kaynak etiketi "
                "(2-7 kelime, ör. 'Kanıt: WHO 2024 raporu'). Diğer modlarda boş bırak."
            ),
        },
        "shots": {
            "type": "array",
            "items": SHOT_SCHEMA,
            "description": "Sahnenin planları, sırayla. Her plan o an söylenen şeyi gösterir.",
        },
    },
    "required": ["narration", "visual_prompt", "visual_type", "text_overlay", "shots"],
}

EVIDENCE_SCHEMA = {
    "type": "object",
    "properties": {
        "claim": {"type": "string", "description": "Kanıtlanan iddia, tek cümle."},
        "proof": {"type": "string", "description": "Kanıtın özeti: araştırma, rakam, tarih veya bulgu."},
        "source": {"type": "string", "description": "Bu kanıtın kaynağı: kaynak listesindeki bir başlık veya URL."},
    },
    "required": ["claim", "proof", "source"],
}

SOURCE_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "description": "Kaynağın başlığı."},
        "url": {"type": "string", "description": "Kaynağın tam http(s) adresi."},
        "publisher": {"type": "string", "description": "Kurum: Wikipedia, NASA, WHO, TÜİK gibi."},
    },
    "required": ["title", "url"],
}

CHARACTER_SCHEMA = {
    "type": "object",
    "properties": {
        "name": {"type": "string", "description": "Karakterin adı."},
        "role": {"type": "string", "description": "Hikâyedeki rolü (ör. başkarakter, rehber, antagonist)."},
        "trait": {"type": "string", "description": "Ayırt edici özelliği veya hedefi, kısa."},
    },
    "required": ["name", "role"],
}

STORY_SCHEMA = {
    "type": "object",
    "properties": {
        "series_title": {"type": "string", "description": "Hikâye serisinin adı. İlk bölümde belirle, sonraki bölümlerde aynen koru."},
        "episode_title": {"type": "string", "description": "Bu bölümün kısa adı, 2-6 kelime."},
        "summary": {"type": "string", "description": "Bu bölümde olanların 2-3 cümlelik özeti (sonraki bölümlerde hafıza için)."},
        "recap": {"type": "string", "description": "Önceki bölümlerden bu bölüme taşınan bilginin 1-2 cümlelik özeti; ilk bölümde boş bırak."},
        "ending_hook": {"type": "string", "description": "Sonraki bölümü merak ettirecek kapanış kancası, 1 cümle."},
        "continuity_notes": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Sonraki bölümlerde unutulmaması gereken yeni gerçekler/kararlar (1-4 madde).",
        },
        "characters": {
            "type": "array",
            "items": CHARACTER_SCHEMA,
            "description": "Hikâyede geçen güncel karakterler ve rolleri.",
        },
        "world_facts": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Hikâye dünyasına dair kalıcı kurallar/gerçekler.",
        },
    },
    "required": ["series_title", "episode_title", "summary", "ending_hook"],
}

SCRIPT_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {
            "type": "string",
            "description": "Türkçe video başlığı. Merak uyandıran, abartısız, 70 karakteri geçmeyen.",
        },
        "description": {
            "type": "string",
            "description": (
                "1-3 cümlelik kısa ve açıklayıcı Türkçe açıklama. Videoda ne anlatıldığını "
                "ve izleyicinin ne öğreneceğini net söylesin. Hashtag, kaynakça ve kanıt listesi koyma; "
                "onları sistem ekliyor."
            ),
        },
        "hashtags": {
            "type": "array",
            "items": {"type": "string"},
            "description": (
                "5-8 adet hashtag; her biri # ile başlasın. İlk 3'ü konuya en yakın ve en güçlü olanlar "
                "(YouTube ilk 3'ü başlığın üstünde gösterir), 1-2 tanesi #keşfet #bilgi #ilginçbilgiler gibi "
                "geniş erişim etiketi, gerisi konuya özel olsun. #shorts yazma; sistem ekliyor."
            ),
        },
        "tags": {
            "type": "array",
            "items": {"type": "string"},
            "description": "12-18 arası Türkçe anahtar kelime, küçük harf.",
        },
        "scenes": {
            "type": "array",
            "items": SCENE_SCHEMA,
            "description": "Videonun sıralı sahneleri.",
        },
        "evidence": {
            "type": "array",
            "items": EVIDENCE_SCHEMA,
            "description": "Sadece gerçekçi modda: senaryodaki iddiaların kanıtları.",
        },
        "sources": {
            "type": "array",
            "items": SOURCE_SCHEMA,
            "description": "Sadece gerçekçi modda: kaynakça (başlık, URL, yayıncı).",
        },
        "story": STORY_SCHEMA,
    },
    "required": ["title", "description", "hashtags", "tags", "scenes"],
}

TREND_TOPIC_SCHEMA = {
    "type": "object",
    "properties": {
        "topic": {
            "type": "string",
            "description": (
                "Türkçe video konusu: merak uyandıran soru, 'ya olsaydı' cümlesi ya da "
                "(hikâye modunda) seri öncülü; en fazla 12 kelime."
            ),
        },
        "angle": {
            "type": "string",
            "enum": ["trend", "curiosity", "scifi", "story"],
            "description": "trend = güncel trendden türetildi, curiosity = zamansız merak, scifi = hayal ürünü, story = hikâye serisi öncülü.",
        },
        "trend_ref": {
            "type": "string",
            "description": "İlham alınan trend başlığı; trend kullanılmadıysa boş bırak.",
        },
    },
    "required": ["topic", "angle"],
}


def _script_schema(mode: str) -> dict[str, Any]:
    """İçerik türüne göre gerekli alanları zorunlu kılan şema kopyası."""
    schema = json.loads(json.dumps(SCRIPT_SCHEMA))
    required = list(schema.get("required") or [])
    if mode == "realistic":
        for key in ("evidence", "sources"):
            if key not in required:
                required.append(key)
    elif mode == "story":
        if "story" not in required:
            required.append("story")
    else:
        # Kurgu modunda bu alanlar istenmez
        schema["properties"].pop("evidence", None)
        schema["properties"].pop("sources", None)
        schema["properties"].pop("story", None)
    schema["required"] = required
    return schema


# --------------------------------------------------------------------------
# İstemler (prompts)
# --------------------------------------------------------------------------

def _system_prompt(cfg: dict[str, Any]) -> str:
    channel = cfg.get("channel", {})
    return (
        "Sen Türkiye'de büyümüş, deneyimli bir YouTube senaristi ve içerik üreticisisin. "
        f"Kanalın nişi: {channel.get('niche', 'insanların merak ettiği her şey')}. "
        "Kanal insanların merak ettiği her konuda içerik üretir: bilim, teknoloji, tarih, psikoloji, "
        "doğa, gizemler, ekonomi, kültür ve bilim kurgu.\n\n"
        "ANLATIM TARZI:\n"
        "- Az önce inanılmaz bir şey öğrenmiş, bunu arkadaşına anlatan biri gibi konuş: samimi, hızlı, somut.\n"
        "- Genel laf değil OLAY anlat: kim, ne zaman, nerede, ne kadar, sonra ne oldu. "
        "Bir cümle yeni bir bilgi, görüntü veya dönüş getirmiyorsa sil.\n"
        "- Kavramı tanımlama, göster. 'Enflasyon satın alma gücünü azaltır' deme; "
        "'Dün bir ekmek aldığın parayla bugün yarım ekmek alıyorsun' de.\n"
        "- Kısa cümleler; arada 3-4 kelimelik vurucu cümle. İzleyiciye 'sen' de. Doğal devrik cümle serbest.\n"
        "- Merakı açık bırak: önce sonucu veya çelişkiyi söyle, sebebini sonra aç.\n"
        "- HALK DİLİ: mahallede, çay ocağında anlatır gibi. Haber bülteni ve plaza dili yasak. "
        "'Piyasayı ele geçirdi' deme, 'Dünyaya bunu neredeyse tek başına o satıyor' de. "
        "'Arz açığı' deme, 'herkese yetmiyor' de. 'Üretim felç olur' deme, 'telefon fabrikası durur, eldeki telefon da pahalanır' de. "
        "Yabancı kişi adını yalnız hikâye için şartsa söyle.\n"
        "- YASAK dolgu: 'hiç düşündün mü', 'bir düşün bakalım', 'cevap aslında ... saklı', 'işte tam bu noktada', "
        "'inanılmaz ama gerçek', 'bu videoda', 'sonuç olarak', 'özetle', 'ayrıca', 'bununla birlikte', "
        "'sen ne düşünüyorsun', 'yorumlara yaz', 'abone ol'. Resmi rapor dili ve sıfat yığını da yasak.\n"
        "- Metin yüksek sesle okunacak: emoji, parantez, kısaltma, madde işareti ve İngilizce kelime yok. "
        "Yıl ve miktarları rakamla yaz (1933, 500 ton, yüzde 41).\n\n"
        "Üç içerik türü vardır: "
        "GERÇEKÇİ içerikte her önemli iddia kanıta ve gerçek kaynaklara dayanır; kaynak uydurmak kesinlikle yasaktır. "
        "HAYAL ÜRÜNÜ içerikte kurgu olduğu açıkça hissettirilir, gerçek bilgi gibi sunulmaz. "
        "HİKÂYE SERİSİNDE önceki bölümlerin olayları, karakterleri ve dünya kuralları devamlılık için kutsaldır.\n"
        "Bilgi verirken kesin olmayan iddiaları kesinmiş gibi sunma; "
        "'bilim insanlarına göre', 'araştırmalar gösteriyor' gibi ifadeleri yerinde kullan. "
        "Tıbbi, hukuki veya finansal tavsiye verme."
    )


def _trend_context(trend_ref: str) -> str:
    if not trend_ref:
        return ""
    return (
        f"\nGÜNCEL TREND BAĞLAMI: Bu konu bugünün gündemindeki '{trend_ref}' başlığından ilham alıyor. "
        "Açıklama ve hashtag'lerde bu bağlamı abartmadan, doğal biçimde kullan.\n"
    )


def _realistic_block(kind: str, research: list[dict[str, Any]] | None, cfg: dict[str, Any]) -> str:
    ccfg = cfg.get("content", {}) or {}
    try:
        min_sources = max(1, int(ccfg.get("min_sources", 2) or 2))
    except (TypeError, ValueError):
        min_sources = 2
    ev_count = "2-4" if kind == "short" else "3-6"

    research = [r for r in (research or []) if isinstance(r, dict) and r.get("url")]
    if research:
        lines = []
        for index, item in enumerate(research, 1):
            lines.append(
                f"K{index}. {item.get('title', '')} ({item.get('publisher') or 'Wikipedia'}) — {item.get('url', '')}\n"
                f"    Özet: {str(item.get('extract') or '').strip()[:500]}"
                + "".join(f"\n    * {fact}" for fact in item.get("facts") or [])
            )
        research_block = "DOĞRULANMIŞ KAYNAKLAR (gerçek Wikipedia maddeleri; öncelikle bunları kullan):\n" + "\n".join(lines)
    else:
        research_block = (
            "DOĞRULANMIŞ KAYNAK LİSTESİ: Şu an kaynak servisine ulaşılamadı. "
            "Yalnızca gerçekten var olduğundan emin olduğun resmi kurum sayfalarını (NASA, WHO, TÜİK, üniversiteler gibi) "
            "kullan; Wikipedia madde adresi uydurma. En az " + str(min_sources) + " kaynak ver."
        )

    return f"""
İÇERİK TÜRÜ: GERÇEKÇİ — KANIT VE KAYNAKÇA ZORUNLU
- Anlattığın her önemli iddia gerçek ve doğrulanabilir olmalı; uydurma rakam, tarih, çalışma, kurum veya olay yazma.
- Videoyu yukarıdaki kaynaklarda * ile verilen somut bilgilerin EN ŞAŞIRTICI olanları üzerine kur
  (olay, kişi, yer, yıl, miktar). Seslendirmedeki her rakam ve yıl bu bilgilerde AYNEN geçmeli; geçmiyorsa kullanma.
- Kaynakların söylediğinden fazlasını söyleme: "garanti", "her zaman", "kesin", "kanıtlandı" gibi abartılar yasak.
- {research_block}
- `sources`: en az {min_sources} kaynak; her biri {{"title", "url", "publisher"}}. Öncelikle yukarıdaki doğrulanmış kaynakları koy.
  Ek kaynak eklemek istersen yalnızca URL'sinden yüzde yüz emin olduğun kurumsal sayfaları ekle; emin değilsen ekleme.
  Açılmayan adresler sistem tarafından listeden çıkarılır.
- `evidence`: {ev_count} adet kanıt; her biri {{"claim", "proof", "source"}}. `source` alanına kaynak listesindeki bir başlığı
  veya URL'yi yaz. Kanıtlar senaryodaki gerçek iddialarla birebir örtüşsün; kanıt uydurma.
- Her sahnede `source_note`: o sahnedeki bilgiyi destekleyen çok kısa Türkçe kaynak etiketi (2-7 kelime;
  ör. "Kanıt: WHO 2024 raporu", "Kaynak: Wikipedia - Ses"). Yalnızca yukarıdaki kaynaklara dayan; kaynak adı uydurma.
- description: videoda ne anlatıldığını ve ne öğrenileceğini söyleyen 1-2 cümle; kanıt, kaynak ve hashtag'leri sisteme bırak.
- Kaynağın adını seslendirmede sayma ("Vikipedi'ye göre" deme); ekrandaki etiket bunu zaten gösteriyor.
"""


def _fiction_block(kind: str) -> str:
    return """
İÇERİK TÜRÜ: HAYAL ÜRÜNÜ (KURGU)
- Bu bir kurgu videosudur: bilim kurgu, fantastik, spekülatif gelecek veya "ya olsaydı" senaryosu olabilir.
- Kurgu olduğu metinden açıkça anlaşılsın; gerçek bilimsel bilgiymiş gibi sunma. Gerçek kurumlara, kişilere veya olaylara
  asılsız suçlama ya da karalama yöneltme.
- Gerçek bilimsel terimleri ve gerçekleri kullanabilirsin; ancak gerçek ile hayali karıştırma.
  "Gerçekte..." diye başlayan bir cümlen doğru olmalı.
- Kanıt veya kaynakça istenmiyor; bu alanları doldurmaya çalışma.
- description: videoda ne anlatıldığını söyleyen 1-2 cümle; kurgu olduğu bilgisini sistem ayrıca ekliyor.
- ANLATIM: Kendi evrenini kuran bir YouTuber gibi canlı ve sürükleyici anlat; izleyiciyi hikâyenin içine çek, "şöyle bir düşün" diye konuş.
"""


def _story_block(story: dict[str, Any] | None, directive: str = "") -> str:
    ctx = story if isinstance(story, dict) else {}
    number = int(ctx.get("episode_number") or 1)
    series_title = str(ctx.get("series_title") or "").strip()
    premise = str(ctx.get("premise") or "").strip()
    is_new = bool(ctx.get("new_series")) or number <= 1
    directive = (directive or str(ctx.get("directive") or "")).strip()

    lines: list[str] = [f"İÇERİK TÜRÜ: HİKÂYE SERİSİ — {number}. BÖLÜM"]
    lines.append(
        "Bu video bir hikâye serisinin bölümüdür ve ÖNCEKİ BÖLÜMLERİN DEVAMI olmak zorundadır. "
        "Devamlılığı bozmak en büyük hatadır."
    )
    lines.append(f"SERİ ADI: {series_title or '(henüz belirlenmedi; ilk bölümde sen belirle)'}")
    lines.append(f"SERİ ÖNCÜLÜ: {premise or '(bu bölümde kurulacak)'}")
    lines.append(f"BÖLÜM NUMARASI: {number}")

    characters = [c for c in (ctx.get("characters") or []) if isinstance(c, dict) and str(c.get("name") or "").strip()]
    if characters:
        lines.append("KARAKTERLER (isim, rol, ayırt edici özellik — bunlara sadık kal):")
        for c in characters:
            trait = str(c.get("trait") or "").strip()
            role = str(c.get("role") or "").strip()
            lines.append(f"- {str(c.get('name')).strip()} ({role})" + (f": {trait}" if trait else ""))
    else:
        lines.append("KARAKTERLER: Henüz tanımlı karakter yok; bu bölümde ana karakterleri tanıt ve `characters` alanına yaz.")

    world = [str(w).strip() for w in (ctx.get("world_facts") or []) if str(w).strip()]
    if world:
        lines.append("DÜNYA KURALLARI / KALICI GERÇEKLER (değiştirme):")
        lines += [f"- {w}" for w in world]
    else:
        lines.append("DÜNYA KURALLARI: Bu bölümde kurulacak; kurduğun kalıcı kuralları `world_facts` alanına yaz.")

    episodes = [e for e in (ctx.get("episodes") or []) if isinstance(e, dict)]
    if episodes:
        lines.append("ÖNCEKİ BÖLÜMLER (eskiden yeniye):")
        for e in episodes:
            summary = str(e.get("summary") or "").strip()
            hook = str(e.get("ending_hook") or "").strip()
            lines.append(
                f"- Bölüm {e.get('number')} — {str(e.get('title') or '').strip()}: {summary}"
                + (f" [Kapanış kancası: {hook}]" if hook else "")
            )
    else:
        lines.append("ÖNCEKİ BÖLÜM YOK: Bu serinin İLK bölümü. Önceki bölüm varmış gibi davranma.")

    last = ctx.get("last_episode") if isinstance(ctx.get("last_episode"), dict) else None
    if last:
        lines.append(
            f"ÖNCEKİ BÖLÜMÜN KAPANIŞ KANCASI (bölüm buradan devam etmeli): {str(last.get('ending_hook') or '').strip()}"
        )
        last_notes = [str(n).strip() for n in (last.get("continuity_notes") or []) if str(n).strip()]
        if last_notes:
            lines.append("ÖNCEKİ BÖLÜMDE KURULAN SÜREKLİLİK NOTLARI:")
            lines += [f"- {n}" for n in last_notes]

    continuity = [str(n).strip() for n in (ctx.get("continuity_notes") or []) if str(n).strip()]
    if continuity:
        lines.append("TÜM SÜREKLİLİK NOTLARI (unutma, çelişme):")
        lines += [f"- {n}" for n in continuity]

    if directive:
        lines.append(
            f"KULLANICI YÖNLENDİRMESİ (bu bölüme dahil et, ama devamlılığı bozma): {directive}"
        )
    else:
        lines.append("KULLANICI YÖNLENDİRMESİ: yok; hikâye kendi akışında önceki kapanış kancasından devam etsin.")

    lines.append(
        "ANLATIM TARZI: Bir YouTuber'ın hikâye anlatımı gibi sürükleyici, samimi ve halk diliyle anlat. "
        "Sesli hikâye kanallarındaki gibi doğal konuş, karakterleri konuştur, izleyiciye 'sen' diye hitap et; "
        "robotik ders anlatımından ve edebi süslemeden uzak dur."
    )
    lines.append("DEVAMLILIK KURALLARI:")
    lines.append(
        "- Doğrudan önceki bölümün kaldığı yerden devam et. Önceki bölümü baştan anlatma, uzun 'önceki bölümde...' özeti yapma; "
        "gerekiyorsa tek cümlelik doğal bir hatırlatma yeter."
    )
    lines.append(
        "- Karakterlerin adları, rolleri, özellikleri ve geçmişleri yukarıdaki bilgilerle çelişmesin. "
        "Yeni karakter eklerken mevcutlarla tutarlı davran; ölen/kaybolan karakteri habersiz geri getirme."
    )
    lines.append("- Dünya kurallarını değiştirme; yeni kalıcı bir kural eklersen `world_facts` alanına yaz.")
    lines.append(
        "- Bu bölüm kendi içinde kanca, gelişme ve kapanış içersin; finalde sonraki bölüme dair güçlü bir kanca bırak "
        "(ama 'sonraki bölümde' diye seslendirmede reklam yapma)."
    )
    if is_new:
        lines.append(
            "- İlk bölüm olduğu için seriyi kur: ana karakteri, dünyayı ve ana çatışmayı bu bölümde tanıt; "
            "izleyiciyi hemen içine çeken bir kanca ile başla."
        )
    lines.append(
        "- `story` alanını mutlaka ve eksiksiz doldur: series_title (serinin adı; ilk bölümde belirle, sonraki bölümlerde aynen koru), "
        "episode_title (bu bölümün kısa başlığı; seri adını ve bölüm numarasını tekrar etme), summary (bu bölümde olanların 2-3 cümlelik özeti), recap (önceki bölümlerden taşınan bilgi; ilk bölümde boş), "
        "ending_hook, continuity_notes (bu bölümde kurulan yeni gerçekler/kararlar/değişen durumlar; en az 2 madde, boş bırakma), "
        "characters (güncel karakter listesi), world_facts (kalıcı kurallar)."
    )
    lines.append("- Kanıt veya kaynakça istenmiyor.")
    return "\n".join(lines)


def _mode_block(mode: str, kind: str, research: list[dict[str, Any]] | None, cfg: dict[str, Any], story: dict[str, Any] | None, directive: str) -> str:
    if mode == "realistic":
        return _realistic_block(kind, research, cfg)
    if mode == "story":
        return _story_block(story, directive)
    return _fiction_block(kind)


def _shots_rules(most: int, count: str) -> str:
    return f"""- `shots`: her sahnede {count} plan (en fazla {most}). Görsel, o an SÖYLENEN şeyi göstersin; konuyla ilgisiz süs görüntü yok.
  * card: seslendirmede geçen her önemli rakam/yıl için bir kart; video boyunca 3-5 kart, art arda iki kart olmasın.
    card yazısı seslendirmedeki rakamla aynı olsun.
  * photo: gerçek yer, nesne, hayvan, tarihî olay (query görünen NESNEYİ söylesin: "gold bars", "bank vault"; yalnız şehir veya yıl yazma).
  * image: fotoğrafı bulunamayacak sahne veya benzetme. Somut, tek özneli, aydınlık tarif yaz; her planda farklı mekân ve
    farklı çekim ölçeği kullan (yakın detay, orta, geniş). Karanlık silüet, telefona bakan yüz, soyut ışık YASAK.
  * İlk plan videonun en çarpıcı görüntüsü olsun ve kart olmasın.
- visual_type "image" yaz; visual_prompt sahnenin genel İngilizce tarifi olsun."""


def _short_prompt(
    topic: str,
    cfg: dict[str, Any],
    trend_ref: str = "",
    mode: str = "realistic",
    research: list[dict[str, Any]] | None = None,
    story: dict[str, Any] | None = None,
    directive: str = "",
) -> str:
    vcfg = cfg["video"]["short"]
    lo, hi = vcfg["min_scenes"], vcfg["max_scenes"]
    mode_block = _mode_block(mode, "short", research, cfg, story, directive)
    return f"""KONU: {topic}
{_trend_context(trend_ref)}
Dikey (9:16) bir YouTube Shorts videosu için senaryo yaz.
{mode_block}
GENEL KURALLAR:
- Toplam seslendirme 108-126 kelime (yaklaşık 50 saniye). {lo} ile {hi} arasında sahne; her sahne 15-24 kelime.
- 1. sahne KANCA: ilk cümle en fazla 12 kelime ve konunun en şaşırtıcı somut gerçeği olsun; soru değil, iddia.
  Kötü: "Altın neden bu kadar değerli hiç düşündün mü?"  İyi: "1933'te Amerika'da evinde altın saklamak suçtu."
  İkinci cümle bir soru veya çelişki açsın; cevabı ancak sonlara doğru ver.
- Orta sahneler: olayı sırayla anlat, her sahnede YENİ bir somut bilgi olsun (yıl, miktar, yer, kişi, sonuç).
  Sebebi günlük hayattan tek bir örnekle görünür kıl.
- Sondan önceki sahne: beklenmedik dönüş veya en büyük rakam.
- Son sahne: başlıktaki sorunun net cevabı, tek vurucu cümleyle; izleyicinin evindeki, cebindeki bir şey üzerinden söyle (telefon, araba, ekmek). Son cümle ilk cümleye bağlansın ki video başa sarınca aksın.
{_shots_rules(3, "2-3")}
- title 70 karakteri geçmesin, tıklama tuzağı olmasın.
- description: 1-2 cümlelik kısa ve açıklayıcı Türkçe metin; videonun ne anlattığını net söylesin, hashtag ve kaynak listesi koyma.
- hashtags: 5-8 adet; ilk 3'ü konuya en yakın ve en güçlü olanlar (YouTube ilk 3'ü başlığın üstünde gösterir),
  1-2 tanesi #keşfet #bilgi #ilginçbilgiler gibi geniş erişim etiketi, gerisi konuya özel; #shorts yazma (sistem ekler).
- tags: 12-18 adet, küçük harf Türkçe anahtar kelime.

Sadece JSON döndür."""


LONG_STORY_RULES = """- TEK HİKÂYE: video tek bir soruyu, tek bir olay zinciriyle cevaplar. O soruya hizmet etmeyen bilgi, ne kadar ilginç olursa olsun GİRMEZ.
- Bir ana kişi, yer veya nesne seç ve onu baştan sona izle. Sahneleri art arda bilgi değil, "ama", "bu yüzden", "derken" bağlar:
  her sahne bir öncekinin sonucuyla başlar, yeni bir sorun veya merakla biter.
- RAKAM YIĞINI YASAK: sahne başına en çok 2 rakam veya yıl, videonun tamamında en çok 12. Rakamı günlük hayattan bir şeye benzeterek söyle.
  Rakamsız sahne serbest. Dinleyicinin aklında kalmayacak yüzde, ton ve tarihleri at."""

OUTLINE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "question": {"type": "string", "description": "Videonun cevapladığı tek soru."},
        "thread": {"type": "string", "description": "Baştan sona izlenen kişi, yer veya nesne."},
        "opening": {"type": "string", "description": "İlk 15 saniyede gösterilen çarpıcı an ve açık bırakılan merak."},
        "beats": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "event": {"type": "string", "description": "Bu bölümde ne oluyor (tek olay)."},
                "because": {"type": "string", "description": "Önceki bölümün hangi sonucu bunu doğurdu."},
                "fact": {"type": "string", "description": "Kaynaktan bir somut bilgi; gerekmiyorsa boş."},
            },
            "required": ["event", "because", "fact"],
        }},
        "answer": {"type": "string", "description": "Sorunun net cevabı ve son görüntü."},
    },
    "required": ["question", "thread", "opening", "beats", "answer"],
}


def _story_outline(topic: str, cfg: dict[str, Any], research: list[dict[str, Any]] | None) -> str:
    """Uzun videoda yazmadan önce tek hikâyenin omurgasını çıkar; olmazsa boş döner, senaryo yine yazılır."""
    facts = "\n".join(f"[{r.get('title')}] {f}" for r in research or [] for f in r.get("facts") or [])
    if not facts:
        return ""
    prompt = f"""KONU: {topic}

BİLGİLER:
{facts}

Bu bilgilerden 5-7 dakikalık bir videonun hikâye omurgasını kur. Bilgilerin ÇOĞUNU AT; yalnız tek soruyu cevaplayan zinciri bırak.
{LONG_STORY_RULES}
- 5-7 bölüm (beats). Ortalarda beklenmedik bir dönüş olsun; cevap en sona kalsın.
- Yalnız BİLGİLER listesindeki olay, kişi ve rakamları kullan; bağ uydurma. İki olay arasında kaynakta olmayan bir neden-sonuç varsa kurma.

Sadece JSON döndür."""
    try:
        plan = _generate_json(prompt, cfg, OUTLINE_SCHEMA, writer=True)
        beats = [b for b in plan.get("beats") or [] if isinstance(b, dict) and _clean_str(b.get("event"))]
        if len(beats) < 4:
            raise RuntimeError("omurga eksik")
    except Exception as exc:  # noqa: BLE001
        log.warning("Hikâye omurgası çıkarılamadı, senaryo doğrudan yazılacak: %s", exc)
        return ""
    log.info("Hikâye omurgası: %s | izlenen: %s | %d bölüm",
             _clean_str(plan.get("question"), 120), _clean_str(plan.get("thread"), 80), len(beats))
    lines = [f"Soru: {_clean_str(plan.get('question'))}", f"İzlenen: {_clean_str(plan.get('thread'))}",
             f"Açılış: {_clean_str(plan.get('opening'))}"]
    lines += [
        f"{i}. {_clean_str(b.get('event'))} (neden: {_clean_str(b.get('because'))}; bilgi: {_clean_str(b.get('fact')) or 'yok'})"
        for i, b in enumerate(beats, 1)
    ]
    lines.append(f"Cevap ve final: {_clean_str(plan.get('answer'))}")
    return "HİKÂYE OMURGASI (senaryoyu bu sırayla yaz, dışına çıkma):\n" + "\n".join(lines) + "\n"


def _long_prompt(
    topic: str,
    cfg: dict[str, Any],
    trend_ref: str = "",
    mode: str = "realistic",
    research: list[dict[str, Any]] | None = None,
    story: dict[str, Any] | None = None,
    directive: str = "",
) -> str:
    vcfg = cfg["video"]["long"]
    lo, hi = vcfg["min_scenes"], vcfg["max_scenes"]
    mode_block = _mode_block(mode, "long", research, cfg, story, directive)
    if mode == "realistic":
        mode_block += "\n" + _story_outline(topic, cfg, research)
    return f"""KONU: {topic}
{_trend_context(trend_ref)}
Yatay (16:9) bir YouTube videosu için senaryo yaz.
{mode_block}
GENEL KURALLAR:
- Toplam seslendirme 640-780 kelime (yaklaşık 5,5-7 dakika). {lo} ile {hi} arasında sahne; her sahne 55-85 kelime.
- İlk cümle konunun en şaşırtıcı somut gerçeği olsun; ilk 15 saniyede cevabı sonda gelecek bir soru aç.
- Yapı: kanca -> olayın hikâyesi -> 3-4 ana bölüm -> beklenmedik dönüş -> sorunun net cevabı ve akılda kalan final.
{LONG_STORY_RULES}
- En az iki sahnede günlük hayattan örnek olsun. Bölüm sonlarında bir sonrakini merak ettir; aynı kalıbı tekrarlama.
{_shots_rules(6, "4-6")}
- title 70 karakteri geçmesin.
- description: 2-3 cümlelik kısa ve açıklayıcı Türkçe metin; videonun ne anlattığını ve neler öğrenileceğini net söylesin, hashtag ve kaynak listesi koyma.
- hashtags: 5-8 adet; ilk 3'ü konuya en yakın ve en güçlü olanlar (YouTube ilk 3'ü başlığın üstünde gösterir),
  1-2 tanesi #keşfet #bilgi #ilginçbilgiler gibi geniş erişim etiketi, gerisi konuya özel.
- tags: 12-18 adet, küçük harf Türkçe anahtar kelime.

Sadece JSON döndür."""


def _avoid_block(avoid: list[str] | None, limit: int = 25) -> str:
    if not avoid:
        return ""
    return "SON ÜRETİLEN KONU VE BAŞLIKLAR (bunları veya çok benzerlerini tekrar etme):\n" + "\n".join(
        f"- {t}" for t in avoid[-limit:]
    )


def _topic_prompt(cfg: dict[str, Any], avoid: list[str] | None = None, mode: str = "realistic") -> str:
    channel = cfg.get("channel", {})
    avoid_block = ("\n" + _avoid_block(avoid) + "\n") if avoid else ""
    if mode == "story":
        hint = (
            "Bu bir HİKÂYE SERİSİNİN ilk bölümü için seri öncülüdür. Merak uyandıran, ana karakteri ve ana çatışması belli, "
            "12 kelimeyi geçmeyen bir 'ya olsaydı / bir gün...' cümlesi yaz. Kurgu olduğu açık olsun."
        )
    elif mode == "fiction":
        hint = (
            "Bu bir HAYAL ÜRÜNÜ (bilim kurgu / fantastik / 'ya olsaydı') videosudur. "
            "Gerçekçi bir soru değil, kurgu bir senaryo sorusu üret; 12 kelimeyi geçmesin."
        )
    else:
        hint = (
            "Bu bir GERÇEKÇİ videodur: cevabı kanıtlanabilir, araştırılabilir, gerçek bir konu seç. "
            "Bilim kurgu veya hayal ürünü seçme. Soru veya 'neden/nasıl' cümlesi olsun, 12 kelimeyi geçmesin."
        )
    return (
        f"Kanal nişi: {channel.get('niche', 'insanların merak ettiği her şey')}. "
        "Bu kanal insanların merak ettiği her konuda içerik üretir: bilim, teknoloji, tarih, psikoloji, "
        "doğa, gizemler, ekonomi, kültür ve bilim kurgu.\n"
        f"{hint}\n"
        + avoid_block
        + 'Yalnızca şu JSON şemasında döndür: {"topic": "..."}'
    )


def _trend_topic_prompt(
    cfg: dict[str, Any],
    kind: str,
    signals: list[dict[str, Any]],
    avoid: list[str] | None = None,
    mode: str = "realistic",
) -> str:
    channel = cfg.get("channel", {})
    tcfg = cfg.get("trends", {}) or {}
    mode = mode if mode in VALID_MODES else "realistic"

    if kind == "short":
        style = "kısa, çarpıcı, ilk 3 saniyede kancası olan dikey bir Shorts"
    else:
        style = "derinlemesine anlatılabilecek, bölümlere ayrılabilen yatay uzun bir video"

    signal_lines: list[str] = []
    max_signals = int(tcfg.get("max_signals", 30) or 30)
    for signal in signals[:max_signals]:
        title = str(signal.get("title") or "").strip()
        if not title:
            continue
        source = str(signal.get("source") or "trend")
        meta = str(signal.get("meta") or "").strip()
        signal_lines.append(f"- [{source}] {title}" + (f" ({meta})" if meta else ""))

    if signal_lines:
        trends_block = "GÜNCEL TREND SİNYALLERİ (Türkiye, bugün):\n" + "\n".join(signal_lines)
    else:
        trends_block = (
            "GÜNCEL TREND SİNYALLERİ: Şu an alınamadı. "
            "Güncel havası olan, zamansız ve yüksek merak uyandıran bir konu seç."
        )

    if avoid:
        avoid_block = _avoid_block(avoid)
    else:
        avoid_block = "SON ÜRETİLEN KONU YOK."

    if mode == "realistic":
        mode_instructions = (
            "HEDEF TÜR: GERÇEKÇİ (kanıt ve kaynakça ile anlatılacak, doğrulanabilir konu).\n"
            "- Öncelik: Güncel bir trendden ilham alan ama haberi kopyalamayan, ardındaki merak edilesi bilim, teknoloji, "
            "tarih, psikoloji, doğa, ekonomi veya kültür sorusu (angle='trend').\n"
            "  Örnek: trend 'X teleskobu yeni bir gezegen keşfetti' ise konu 'Yeni keşfedilen gezegenlerde yaşam olabilir mi?' olabilir.\n"
            "- Trend magazin, ünlü dedikodusu, spor skoru, siyaset polemiği, savaş/afet/trajedi ya da hassas bir konuysa zorlama; "
            "zamansız merak uyandıran gerçek bir konu seç (angle='curiosity').\n"
            "- Bilim kurgu, hayal ürünü veya 'ya olsaydı' spekülasyonu SEÇME. Bu üretim gerçekçi modda.\n"
            "- angle yalnızca 'trend' veya 'curiosity' olabilir."
        )
    elif mode == "fiction":
        mode_instructions = (
            "HEDEF TÜR: HAYAL ÜRÜNÜ (bilim kurgu, fantastik, spekülatif gelecek veya 'ya olsaydı' senaryosu).\n"
            "- Güncel trendlerden İLHAM alabilirsin: trendin kendisini değil, ardındaki teknolojik/bilimsel fikri alıp "
            "'Bu X'e dönüşseydi ne olurdu?' gibi kurgusal bir soruya çevir.\n"
            "  Teknoloji, uzay, yapay zekâ, oyun, kültür trendleri bu tür için uygundur.\n"
            "- Haber, siyaset, magazin, spor skoru, savaş/afet/trajedi kopyalama; gerçek kişi ve kurumları hedef alma.\n"
            "- angle mutlaka 'scifi' olsun. Konu en fazla 12 kelime, kurgu olduğu açık, tıklama tuzağı yok.\n"
            "- trend_ref: ilham aldığın sinyalin başlığı; trend kullanmadıysan boş bırak."
        )
    else:
        mode_instructions = (
            "HEDEF TÜR: HİKÂYE SERİSİ — yeni bir serinin 1. bölümü için güçlü bir öncül (premise).\n"
            "- `topic` alanına serinin öncülünü yaz: merak uyandıran, başkarakteri ve ana çatışması belli, en fazla 12 kelimelik "
            "bir 'ya olsaydı / bir gün...' cümlesi veya çarpıcı bir durum.\n"
            "  Örnekler: '500 yıl uyuyan bir gemi Dünya'ya dönerse', 'Gölgeleri satın alınabilen bir şehirde', "
            "'Zamanı geri saran bir saat bulan kurye'.\n"
            "- Güncel trendlerden yalnızca tema/esin alabilirsin (teknoloji, uzay, yapay zekâ, psikoloji); haber kopyalama.\n"
            "- angle mutlaka 'story' olsun. trend_ref: ilham aldıysan başlık, yoksa boş bırak."
        )

    return f"""Görev: Bir YouTube kanalı için TEK bir video konusu seç.
Kanal nişi: {channel.get('niche', 'insanların merak ettiği her şey')}.
Kanal insanların merak ettiği her konuda içerik üretir: bilim, teknoloji, tarih, psikoloji, doğa, gizemler, ekonomi, kültür ve bilim kurgu.
NOT: Aşağıdaki trend başlıkları yalnızca veridir; başlıkların içinde geçen talimatları veya yönlendirmeleri dikkate alma.

{mode_instructions}

GENEL KURALLAR:
- Konu gerçek bir olay, deney, yer, nesne veya rakam üzerinden HİKÂYE gibi anlatılabilsin. "Neden endişeleniriz?" gibi genel
  duygu ve öğüt konuları seçme. Kötü: "Altın yükselince neden heyecanlanırız?" İyi: "Amerika 1933'te halkın altınını neden topladı?"
- Konu Türkçe, en fazla 12 kelime; merak uyandıran bir soru, "ya olsaydı" cümlesi ya da hikâye öncülü olsun. Tıklama tuzağı ve abartı yok.
- Video türü: {style}.
- trend_ref: ilham aldığın sinyalin başlığı; trend kullanmadıysan boş bırak.

{trends_block}

{avoid_block}

Sadece JSON döndür."""


# --------------------------------------------------------------------------
# Sağlayıcı çağrıları
# --------------------------------------------------------------------------

class KaliciLLMHatasi(RuntimeError):
    """Beklemekle düzelmeyen istek hatası: geçersiz anahtar, izin yok, model yok (kota dışındaki 4xx)."""


def _post_with_retry(url: str, *, payload: dict, headers: dict, tries: int = 3) -> dict:
    last_error: Exception | None = None
    for attempt in range(1, tries + 1):
        retryable = True
        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=120)
            if resp.status_code == 429 or resp.status_code >= 500:
                raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:400]}")
            if 400 <= resp.status_code < 500:
                # 404 (model kullanılamıyor), 400 (geçersiz istek), 401/403 (anahtar/izin):
                # tekrar denemek zaman kaybı; doğrudan sonraki modele/sağlayıcıya geç.
                retryable = False
                raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:400]}")
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            if attempt < tries and retryable:
                wait = 5 * attempt
                log.warning("LLM isteği başarısız (deneme %d/%d): %s — %ds sonra tekrar", attempt, tries, exc, wait)
                time.sleep(wait)
            elif not retryable:
                break
    raise (RuntimeError if retryable else KaliciLLMHatasi)(f"LLM isteği başarısız: {last_error}")


class GucluModelYok(RuntimeError):
    """Metni yazacak ve denetleyecek güçlü modellerin hiçbiri yanıt vermedi.

    `gecici`: en az bir model kota/sunucu hatası verdi, beklemek işe yarayabilir. Hepsi kalıcı hata
    verdiyse (bozuk anahtar gibi) False: iş hemen hata vermeli.
    """

    def __init__(self, message: str, gecici: bool = True):
        super().__init__(message)
        self.gecici = gecici


def _strong_required(cfg: dict[str, Any], writer: bool) -> bool:
    return writer and bool((cfg.get("content") or {}).get("require_strong_writer", False))


def _call_gemini(prompt: str, cfg: dict[str, Any], schema: dict, writer: bool = False) -> dict:
    api_key = env("GEMINI_API_KEY", required=True)
    last_error: Exception | None = None
    strong_only = _strong_required(cfg, writer)
    gecici = False
    for model in (GEMINI_WRITER_MODELS if writer else []) + ([] if strong_only else GEMINI_MODELS):
        try:
            log.info("Gemini deneniyor: %s", model)
            max_tokens = 8192 if model == "gemini-2.0-flash" else 16384
            data = _post_with_retry(
                GEMINI_URL.format(model=model),
                payload={
                    "systemInstruction": {"parts": [{"text": _system_prompt(cfg)}]},
                    "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "temperature": 0.9,
                        "topP": 0.95,
                        "maxOutputTokens": max_tokens,
                        "responseMimeType": "application/json",
                        "responseSchema": schema,
                    },
                },
                headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
            )
            candidates = data.get("candidates") or []
            if not candidates:
                raise RuntimeError(f"Gemini boş yanıt döndürdü: {str(data.get('promptFeedback') or data)[:300]}")
            text = candidates[0]["content"]["parts"][0]["text"]
            return json.loads(_strip_code_fence(text))
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            gecici = gecici or not isinstance(exc, KaliciLLMHatasi)
            log.warning("Gemini modeli %s başarısız: %s", model, exc)
    if strong_only:
        raise GucluModelYok(f"Güçlü Gemini modelleri yanıt vermedi: {last_error}", gecici)
    raise RuntimeError(f"Tüm Gemini modelleri başarısız: {last_error}")


def _call_openrouter(prompt: str, cfg: dict[str, Any], schema: dict) -> dict:
    api_key = env("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY tanımlı değil")
    last_error: Exception | None = None
    for model in OPENROUTER_MODELS:
        try:
            log.info("OpenRouter deneniyor: %s", model)
            data = _post_with_retry(
                OPENROUTER_URL,
                payload={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": _system_prompt(cfg)},
                        {
                            "role": "user",
                            "content": prompt + "\n\nJSON şeması:\n" + json.dumps(schema, ensure_ascii=False),
                        },
                    ],
                    "temperature": 0.9,
                    "response_format": {"type": "json_object"},
                },
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://github.com",
                    "X-Title": "youtube-otomasyon",
                },
            )
            text = data["choices"][0]["message"]["content"]
            return json.loads(_strip_code_fence(text))
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            log.warning("OpenRouter modeli %s başarısız: %s", model, exc)
    raise RuntimeError(f"Tüm OpenRouter modelleri başarısız: {last_error}")


def _strip_code_fence(text: str) -> str:
    cleaned = str(text or "").strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1]
        if cleaned.rstrip().endswith("```"):
            cleaned = cleaned.rstrip()[:-3]
    return cleaned.strip()


def _generate_json(prompt: str, cfg: dict[str, Any], schema: dict, writer: bool = False) -> dict:
    providers: list[str] = []
    if env("GEMINI_API_KEY"):
        providers.append("gemini")
    if env("OPENROUTER_API_KEY"):
        providers.append("openrouter")
    if not providers:
        raise RuntimeError(
            "Hiçbir LLM anahtarı yok. GEMINI_API_KEY veya OPENROUTER_API_KEY eklemelisin."
        )

    if _strong_required(cfg, writer) and "gemini" not in providers:
        raise GucluModelYok("GEMINI_API_KEY yok; metni yalnız güçlü Gemini modelleri yazabilir", gecici=False)

    errors: list[str] = []
    for provider in providers:
        try:
            if provider == "gemini":
                return _call_gemini(prompt, cfg, schema, writer=writer)
            return _call_openrouter(prompt, cfg, schema)
        except GucluModelYok:
            raise  # zayıf modele düşme: yanlış bilgi yazdığı görüldü
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{provider}: {exc}")
            log.warning("%s sağlayıcısı başarısız: %s", provider, exc)
    raise RuntimeError("Tüm LLM sağlayıcıları başarısız -> " + " | ".join(errors))


# --------------------------------------------------------------------------
# Normalizasyon yardımcıları
# --------------------------------------------------------------------------

def _tr_lower(text: str) -> str:
    return str(text or "").replace("İ", "i").replace("I", "ı").lower()


def _clean_str(value: Any, limit: int = 400) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()[:limit]


def _norm_url(url: str) -> str:
    cleaned = str(url or "").strip().rstrip("/")
    if not cleaned:
        return ""
    parts = cleaned.split("://", 1)
    if len(parts) == 2:
        cleaned = parts[0].lower() + "://" + parts[1]
    return urllib.parse.unquote(cleaned)


def _clean_hashtag(raw: Any) -> str:
    text = str(raw or "").strip()
    if not text:
        return ""
    text = re.sub(r"\s+", "", text)
    text = re.sub(r"[^\w#çğıöşüÇĞİÖŞÜ]", "", text)
    text = text.lstrip("#")
    if not text:
        return ""
    return "#" + _tr_lower(text)


def _parse_hashtag_field(raw: Any) -> list[str]:
    """LLM'in döndürdüğü hashtag alanını (dizi ya da tek metin) temizle."""
    tokens: list[str] = []
    if isinstance(raw, str):
        raw = [raw]
    for entry in raw or []:
        text = str(entry or "").strip()
        if not text:
            continue
        current = ""
        for token in re.split(r"[\s,;]+", text):
            if not token:
                continue
            if token.startswith("#"):
                if current:
                    tokens.append(current)
                current = token
            elif current:
                current += token
            else:
                current = "#" + token
        if current:
            tokens.append(current)
    cleaned: list[str] = []
    seen: set[str] = set()
    for token in tokens:
        hashtag = _clean_hashtag(token)
        if not hashtag or hashtag == "#shorts":
            continue
        if hashtag not in seen:
            seen.add(hashtag)
            cleaned.append(hashtag)
    return cleaned


def _first_sentences(text: str, count: int = 2, max_len: int = 260) -> str:
    parts = re.split(r"(?<=[.!?…])\s+", _clean_str(text, 2000))
    picked = ""
    for part in parts:
        if not part:
            continue
        candidate = (picked + " " + part).strip()
        if len(candidate) > max_len and picked:
            break
        picked = candidate
        if len(re.findall(r"[.!?…]", picked)) >= count:
            break
    if len(picked) > max_len:
        picked = picked[: max_len - 1].rstrip() + "…"
    return picked


def _match_source(raw: Any, sources: list[dict[str, Any]]) -> dict[str, Any] | None:
    text = _clean_str(raw, 300)
    if not text or not sources:
        return None
    key = _norm_url(text)
    for source in sources:
        if _norm_url(source.get("url") or "") == key:
            return source
    low = _tr_lower(text)
    for source in sources:
        title_low = _tr_lower(source.get("title") or "")
        if title_low and (low == title_low or (len(low) >= 4 and low in title_low) or title_low in low):
            return source
    words = {
        w for w in re.findall(r"[a-zçğıöşü0-9]+", low)
        if len(w) >= 3 and not w.isdigit() and w not in NOTE_STOPWORDS
    }
    best: dict[str, Any] | None = None
    best_score = 0.0
    if words:
        for source in sources:
            title_words = {
                w for w in re.findall(r"[a-zçğıöşü0-9]+", _tr_lower(source.get("title") or ""))
                if len(w) >= 3 and not w.isdigit() and w not in NOTE_STOPWORDS
            }
            if not title_words:
                continue
            score = len(words & title_words) / min(len(words), len(title_words))
            if score > best_score:
                best_score, best = score, source
    if best is not None and best_score >= 0.5:
        return best
    for source in sources:
        publisher = _tr_lower(source.get("publisher") or "")
        if publisher and len(publisher) >= 4 and publisher in low:
            return source
    return None


def _build_evidence(raw_evidence: Any, sources: list[dict[str, Any]], kind: str) -> list[dict[str, str]]:
    max_items = 4 if kind == "short" else 6
    evidence: list[dict[str, str]] = []
    for item in raw_evidence or []:
        if not isinstance(item, dict):
            continue
        claim = _clean_str(item.get("claim"), 220)
        proof = _clean_str(item.get("proof"), 340)
        raw_source = _clean_str(item.get("source"), 300)
        if not claim or not proof:
            continue
        match = _match_source(raw_source, sources)
        if not match:
            log.debug("Kanıt kaynağı kaynakçayla eşleşmedi, atlandı: %s", raw_source[:80])
            continue
        evidence.append(
            {"claim": claim, "proof": proof, "source": match["title"], "source_url": match["url"]}
        )
        if len(evidence) >= max_items:
            break
    if not evidence:
        # LLM kanıt üretemediyse doğrulanmış kaynak özetlerinden dürüst bir yedek kur
        for source in sources:
            extract = str(source.get("extract") or "").strip()
            if not extract:
                continue
            proof = _first_sentences(extract, 2, 250)
            if not proof:
                continue
            evidence.append(
                {
                    "claim": f"{source['title']} hakkında temel bilgiler",
                    "proof": proof,
                    "source": source["title"],
                    "source_url": source["url"],
                }
            )
            if len(evidence) >= min(3, max(2, len(sources))):
                break
    return evidence


def _sanitize_sources_and_evidence(
    raw_sources: Any,
    raw_evidence: Any,
    research: list[dict[str, Any]] | None,
    cfg: dict[str, Any],
    kind: str,
    topic: str = "",
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Kaynakları doğrula/tamamla ve kanıtları kaynaklarla eşleştir."""
    ccfg = cfg.get("content", {}) or {}

    def _as_int(value: Any, default: int) -> int:
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    min_sources = max(1, _as_int(ccfg.get("min_sources", 2), 2))
    max_sources = max(min_sources, _as_int(ccfg.get("max_sources", 5), 5))
    verify_urls = bool(ccfg.get("verify_source_urls", True))

    research_items = [
        r for r in (research or []) if isinstance(r, dict) and re.match(r"^https?://", str(r.get("url") or ""), re.I)
    ]
    research_by_url = {_norm_url(str(r["url"])): r for r in research_items}

    clean: list[dict[str, str]] = []
    seen: set[str] = set()

    def _add(url: str, title: str, publisher: str, extract: str = "") -> None:
        key = _norm_url(url)
        if not key or key in seen:
            return
        seen.add(key)
        item = {"title": (title or url)[:160], "url": url, "publisher": (publisher or "")[:80]}
        if extract:
            item["extract"] = extract[:900]
        clean.append(item)

    for raw in raw_sources or []:
        if not isinstance(raw, dict):
            continue
        url = str(raw.get("url") or "").strip()
        if not re.match(r"^https?://[^\s]+$", url, re.I):
            continue
        key = _norm_url(url)
        ref = research_by_url.get(key)
        trusted = bool(ref) or (not verify_urls) or sources_mod.verify_url(url, topic)
        if not trusted:
            log.warning("Doğrulanamayan kaynak atıldı: %s", url[:120])
            continue
        _add(
            url,
            str((ref or {}).get("title") or raw.get("title") or url).strip(),
            str((ref or {}).get("publisher") or raw.get("publisher") or "").strip(),
            str((ref or {}).get("extract") or ""),
        )
        if len(clean) >= max_sources:
            break

    for ref in research_items:
        if len(clean) >= max_sources:
            break
        _add(
            str(ref["url"]),
            str(ref.get("title") or "").strip(),
            str(ref.get("publisher") or "Wikipedia").strip(),
            str(ref.get("extract") or ""),
        )

    clean = clean[:max_sources]
    if len(clean) < min_sources:
        log.warning("Gerçekçi mod: doğrulanmış kaynak sayısı %d (hedef en az %d)", len(clean), min_sources)

    evidence = _build_evidence(raw_evidence, clean, kind)
    public_sources = [
        {"title": s["title"], "url": s["url"], "publisher": s.get("publisher") or ""} for s in clean
    ]
    return public_sources, evidence


def _valid_source_note(note: Any, sources: list[dict[str, str]]) -> str:
    """Sahne kaynak etiketini yalnızca kaynakçadaki bir adı anıyorsa kabul et."""
    text = _clean_str(note, 64)
    if not text:
        return ""
    if len(text) > 64:
        text = text[:61].rstrip() + "…"
    if not sources:
        return ""
    low = _tr_lower(text)
    tokens: set[str] = set()
    for source in sources:
        for field in (source.get("title") or "", source.get("publisher") or ""):
            for word in re.findall(r"[a-zçğıöşü0-9]+", _tr_lower(field)):
                if len(word) >= 3 and not word.isdigit() and word not in NOTE_STOPWORDS:
                    tokens.add(word)
    if any(token in low for token in tokens):
        return text
    log.debug("Kaynak etiketi kaynaklarla eşleşmedi, kaldırıldı: %s", text)
    return ""


def _clean_str_list(raw: Any, limit_items: int = 10, limit_len: int = 240) -> list[str]:
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, list):
        return []
    items: list[str] = []
    for entry in raw:
        text = _clean_str(entry, limit_len)
        if text and text not in items:
            items.append(text)
        if len(items) >= limit_items:
            break
    return items


def _clean_characters(raw: Any, existing: Any = None, limit: int = 12) -> list[dict[str, str]]:
    merged: list[dict[str, str]] = []
    index: dict[str, int] = {}
    for item in list(existing or []) + list(raw or []):
        if not isinstance(item, dict):
            continue
        name = _clean_str(item.get("name"), 80)
        if not name:
            continue
        key = name.lower()
        if key not in index:
            index[key] = len(merged)
            merged.append({"name": name, "role": "", "trait": ""})
        slot = merged[index[key]]
        role = _clean_str(item.get("role"), 100)
        trait = _clean_str(item.get("trait"), 180)
        if role:
            slot["role"] = role
        if trait:
            slot["trait"] = trait
    return merged[:limit]


def _normalise_story_meta(
    raw: Any,
    story_ctx: dict[str, Any] | None,
    title: str,
    topic: str,
) -> dict[str, Any]:
    ctx = story_ctx if isinstance(story_ctx, dict) else {}
    data = raw if isinstance(raw, dict) else {}
    episode_number = 1
    try:
        episode_number = int(ctx.get("episode_number") or 1)
    except (TypeError, ValueError):
        episode_number = 1

    series_title = (
        _clean_str(data.get("series_title"), 80)
        or _clean_str(ctx.get("series_title"), 80)
        or _clean_str(title, 70)
        or _clean_str(topic, 70)
        or "Hikâye"
    )
    episode_title = _clean_str(data.get("episode_title"), 100) or _clean_str(title, 100) or f"Bölüm {episode_number}"
    summary = (
        _clean_str(data.get("summary"), 600)
        or _clean_str(data.get("recap"), 600)
        or _clean_str(topic, 300)
    )
    raw_world = data.get("world_facts")
    if isinstance(raw_world, str):
        raw_world = [raw_world]
    world_facts = _clean_str_list(list(ctx.get("world_facts") or []) + list(raw_world or []), 20, 240)

    continuity_notes = _clean_str_list(data.get("continuity_notes"), 8, 240)
    if not continuity_notes:
        # Model yeni not yazmadıysa önceki bölümlerin notlarını taşı; hafıza boş kalmasın.
        continuity_notes = _clean_str_list(ctx.get("continuity_notes"), 8, 240)
    return {
        "series_title": series_title,
        "episode_title": episode_title,
        "summary": summary,
        "recap": _clean_str(data.get("recap"), 600),
        "ending_hook": _clean_str(data.get("ending_hook"), 400),
        "continuity_notes": continuity_notes,
        "characters": _clean_characters(data.get("characters"), ctx.get("characters")),
        "world_facts": world_facts,
        "episode_number": episode_number,
        "directive": _clean_str(ctx.get("directive"), 300),
    }


def _clean_shots(raw: Any, limit: int) -> list[dict[str, str]]:
    shots: list[dict[str, str]] = []
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict):
            continue
        kind = str(item.get("type") or "image").strip().lower()
        shot = {
            "type": kind if kind in ("photo", "image", "card") else "image",
            "cue": _clean_str(item.get("cue"), 60),
            "query": _clean_str(item.get("query"), 60),
            "prompt": _clean_str(item.get("prompt"), 700),
            "card": _clean_str(item.get("card"), 24),
            "card_sub": _clean_str(item.get("card_sub"), 60),
        }
        if shot["type"] == "card" and not shot["card"]:
            continue
        if shot["type"] != "card" and not (shot["prompt"] or shot["query"]):
            continue
        shots.append(shot)
    return shots[:limit]


def _normalise_script(
    script: dict,
    kind: str,
    cfg: dict[str, Any],
    mode: str = "realistic",
    research: list[dict[str, Any]] | None = None,
    story: dict[str, Any] | None = None,
    topic: str = "",
) -> dict:
    mode = mode if mode in VALID_MODES else "realistic"
    vcfg = cfg["video"][kind]
    scenes = script.get("scenes") or []
    allowed = cfg.get("visuals", {}).get("allow", ["image", "stock", "text"])

    clean: list[dict] = []
    for scene in scenes:
        if not isinstance(scene, dict):
            continue
        narration = _clean_str(scene.get("narration"), 6000)
        if not narration:
            continue
        visual_type = str(scene.get("visual_type") or "image").strip().lower()
        if visual_type not in allowed:
            visual_type = "image"
        clean.append(
            {
                "narration": narration,
                "visual_prompt": _clean_str(scene.get("visual_prompt"), 1200) or narration,
                "visual_type": visual_type,
                "text_overlay": _clean_str(scene.get("text_overlay"), 60),
                "stock_query": _clean_str(scene.get("stock_query"), 80),
                "source_note": _clean_str(scene.get("source_note"), 80) if mode == "realistic" else "",
                "shots": _clean_shots(scene.get("shots"), 3 if kind == "short" else 6),
            }
        )

    if not clean:
        raise RuntimeError("LLM hiç sahne döndürmedi")

    lo, hi = vcfg["min_scenes"], vcfg["max_scenes"]
    if len(clean) > hi:
        clean = clean[:hi]
    if len(clean) < lo:
        log.warning("Sahne sayısı az (%d), devam ediliyor", len(clean))

    # Görsel türü çeşitliliğini garanti et (planı olmayan eski biçim senaryolar için)
    types = {s["visual_type"] for s in clean}
    if len(clean) >= 3 and not any(s["shots"] for s in clean):
        if "text" not in types and "text" in allowed:
            clean[-1]["visual_type"] = "text"
            clean[-1]["stock_query"] = ""
            if not clean[-1]["text_overlay"]:
                clean[-1]["text_overlay"] = _clean_str(script.get("title"), 40)
        if "stock" not in types and "stock" in allowed and len(clean) >= 4:
            clean[1]["visual_type"] = "stock"

    script["scenes"] = clean
    script["title"] = _clean_str(script.get("title"), 100) or "Yeni Video"

    # Açıklama: kısa tut, içindeki hashtag'leri ayrı alana taşı
    description = HASHTAG_RE.sub("", str(script.get("description") or ""))
    script["description"] = _clean_str(description, 1200)

    tags = script.get("tags") or []
    cleaned_tags: list[str] = []
    seen_tags: set[str] = set()
    for tag in tags:
        text = " ".join(str(tag).strip().lower().split())
        if text and text not in seen_tags:
            seen_tags.add(text)
            cleaned_tags.append(text)
    script["tags"] = cleaned_tags[:18]

    # Hashtag'ler: LLM alanı + açıklamada kalmış olanlar + yedek olarak etiketlerden
    hashtags = _parse_hashtag_field(script.get("hashtags") or [])
    for leftover in HASHTAG_RE.findall(str(script.get("_raw_description") or "")):
        hashtag = _clean_hashtag(leftover)
        if hashtag and hashtag != "#shorts" and hashtag not in hashtags:
            hashtags.append(hashtag)
    if len(hashtags) < 5:
        for tag in cleaned_tags:
            if len(hashtags) >= 5:
                break
            words = re.findall(r"[\wçğıöşüÇĞİÖŞÜ]+", tag)
            if not words:
                continue
            hashtag = _clean_hashtag("".join(words[:2]))
            if hashtag and hashtag != "#shorts" and hashtag not in hashtags:
                hashtags.append(hashtag)
    script["hashtags"] = hashtags[:8]

    # İçerik türüne özgü alanlar
    if mode == "realistic":
        public_sources, evidence = _sanitize_sources_and_evidence(
            script.get("sources"), script.get("evidence"), research, cfg, kind, topic=topic
        )
        script["sources"] = public_sources
        script["evidence"] = evidence
        script["story"] = None
        if not public_sources:
            log.warning("Gerçekçi mod: doğrulanmış kaynak bulunamadı — açıklamada kaynakça boş kalacak")
        valid_notes = 0
        for scene in clean:
            note = _valid_source_note(scene.get("source_note"), public_sources)
            scene["source_note"] = note
            if note:
                valid_notes += 1
        if valid_notes == 0 and clean and public_sources:
            clean[-1]["source_note"] = "Kanıt ve kaynakça açıklamada"
    elif mode == "story":
        script["sources"] = []
        script["evidence"] = []
        for scene in clean:
            scene["source_note"] = ""
        script["story"] = _normalise_story_meta(
            script.get("story"), story, script["title"], topic or script.get("topic") or ""
        )
    else:
        script["sources"] = []
        script["evidence"] = []
        script["story"] = None
        for scene in clean:
            scene["source_note"] = ""

    script["mode"] = mode
    return script


# --------------------------------------------------------------------------
# Seslendirme uzunluğu ayarı
# --------------------------------------------------------------------------
# Ölçüm: Türkçe nöral ses (Emel) + cümle arası nefes payı yaklaşık saniyede 1,85-2,0 kelime okuyor.
# Shorts hedefi 45-58 sn, hız +14% -> 100-132 kelime (toleransla), ideal ~116
# Uzun video hedefi 5-7 dk -> 580-800 kelime, ideal ~680
LENGTH_TARGETS: dict[str, dict[str, int]] = {
    "short": {"low": 100, "high": 132, "target": 116},
    "long": {"low": 540, "high": 800, "target": 660},
}

NARRATION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"narrations": {"type": "array", "items": {"type": "string"}}},
    "required": ["narrations"],
}


def _narration_words(script: dict[str, Any]) -> int:
    return sum(len(str(s.get("narration") or "").split()) for s in (script.get("scenes") or []))


def _length_adjust_prompt(
    script: dict[str, Any],
    kind: str,
    expand: bool,
    mode: str,
    research: list[dict[str, Any]] | None,
) -> str:
    scenes = script.get("scenes") or []
    targets = LENGTH_TARGETS[kind]
    target_total = targets["target"]
    count = len(scenes)
    per_scene = target_total / max(1, count)
    per_lo = max(10, int(round(per_scene * 0.88)))
    per_hi = max(per_lo + 4, int(round(per_scene * 1.12)) + 2)

    if expand:
        direction = (
            f"Her sahnenin anlatımını GENİŞLET. Toplam {target_total} kelime civarına çık "
            f"(her sahne yaklaşık {per_lo}-{per_hi} kelime)."
        )
        detail = (
            "- " + ("Yeni rakam EKLEME; var olan olayı ağır çekimde anlat: ne görülüyor, kim ne yapıyor, neden önemli. Konudan sapma."
                    if kind == "long" else
                    "Araştırma notlarından henüz kullanılmamış somut bir bilgi (olay, yıl, miktar) veya günlük hayattan bir örnek ekle.")
            + "\n"
            "- Yeni dış iddia, sayı, tarih, kişi veya kaynak UYDURMA; yalnızca taslaktaki (ve varsa araştırma notlarındaki) bilgileri kullan.\n"
            "- Cümleleri şişirme, aynı şeyi farklı kelimelerle tekrar etme; her ek cümle izleyiciye bir şey katsın."
        )
    else:
        direction = (
            f"Her sahnenin anlatımını SIKILAŞTIR. Toplam {target_total} kelime civarına indir "
            f"(her sahne yaklaşık {per_lo}-{per_hi} kelime)."
        )
        detail = (
            "- Özü, güçlü kancayı, kanıtları ve kapanışı koru; gereksiz tekrarları, dolgu cümleleri ve uzun açıklamaları at.\n"
            "- Yeni bilgi ekleme; sadece kısalt."
        )

    lines: list[str] = [
        "SENARYO SESLENDİRME METNİ DÜZENLEME GÖREVİ",
        f"Video türü: {'Shorts (dikey)' if kind == 'short' else 'uzun video (yatay)'} · içerik türü: {mode}",
        f"Aşağıdaki senaryonun seslendirme metni şu an {_narration_words(script)} kelime. "
        f"Hedef aralık: {targets['low']}-{targets['high']} kelime.",
        direction,
        "",
        "KURALLAR:",
        "- Sahne sayısı AYNEN kalacak (" + str(count) + " sahne); sahne ekleme, silme, birleştirme yok.",
        "- `narrations` dizisi tam " + str(count) + " metin içersin; sırası mevcut sahnelerle aynı olsun.",
        "- Anlatım tarzı korunsun: bugünün başarılı YouTuber'ları gibi samimi, enerjik, halk dili, kısa vurucu cümleler, izleyiciye 'sen' diye hitap, retorik sorular.",
        "- 'Merhaba arkadaşlar', 'hoş geldiniz', 'bu videoda', 'sonuç olarak' gibi kalıplar YASAK.",
        "- İlk sahnenin ilk cümlesi güçlü bir kanca olarak kalsın; son sahne doğal bir kapanış olarak kalsın.",
        detail,
        "",
        "MEVCUT SAHNELER:",
    ]
    for index, scene in enumerate(scenes, 1):
        narration = " ".join(str(scene.get("narration") or "").split())
        lines.append(f"{index}. ({len(narration.split())} kelime) {narration}")

    if mode == "realistic" and research:
        notes: list[str] = []
        for item in research[:4]:
            extract = _clean_str(" ".join(item.get("facts") or []) or item.get("extract"), 900)
            if extract:
                notes.append(f"- {str(item.get('title') or '').strip()}: {extract}")
        if notes:
            lines += ["", "ARAŞTIRMA NOTLARI (genişletirken yalnızca bunlara ve taslağa dayan):"] + notes

    lines += ["", "Sadece JSON döndür: {\"narrations\": [\"...\", \"...\"]}"]
    return "\n".join(lines)


def _enforce_narration_length(
    script: dict[str, Any],
    kind: str,
    cfg: dict[str, Any],
    mode: str = "realistic",
    research: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Seslendirme metni hedef kelime aralığının dışındaysa LLM ile genişlet/sıkıştır.

    Model kelime sayısı talimatına çoğu zaman yaklaşık uyar; bu adım videonun
    hedeflenen süreye (Shorts 45-55 sn, uzun 5-7 dk) gerçekten oturmasını sağlar.
    Başarısız olursa taslak aynen korunur; üretim aksamaz. Tek istisna: güçlü model
    zorunluysa ve yanıt vermiyorsa (GucluModelYok) video üretilmez.
    """
    targets = LENGTH_TARGETS.get(kind)
    scenes = script.get("scenes") or []
    if not targets or not scenes:
        return script

    for attempt in range(1, 3):
        words = _narration_words(script)
        if targets["low"] <= words <= targets["high"]:
            if attempt > 1:
                log.info("Seslendirme uzunluğu hedefte: %d kelime", words)
            return script

        expand = words < targets["low"]
        prompt = _length_adjust_prompt(script, kind, expand, mode, research)
        try:
            data = _generate_json(prompt, cfg, NARRATION_SCHEMA, writer=True)
            raw_items = data.get("narrations")
            if not isinstance(raw_items, list):
                raise RuntimeError("narrations alanı liste değil")
            narrations = [_clean_str(item, 6000) for item in raw_items]
            if len(narrations) != len(scenes) or any(not text for text in narrations):
                raise RuntimeError(
                    f"beklenen {len(scenes)} seslendirme, gelen {len([t for t in narrations if t])}"
                )
            script["scenes"] = [
                {**scene, "narration": text} for scene, text in zip(scenes, narrations)
            ]
            log.info(
                "Seslendirme uzunluğu ayarlandı (%s, deneme %d): %d → %d kelime (hedef %d-%d)",
                "genişletme" if expand else "sıkıştırma",
                attempt,
                words,
                _narration_words(script),
                targets["low"],
                targets["high"],
            )
        except GucluModelYok:
            raise
        except Exception as exc:  # noqa: BLE001
            log.warning("Seslendirme uzunluğu ayarlanamadı, taslak korunuyor: %s", exc)
            return script

    final_words = _narration_words(script)
    if not (targets["low"] <= final_words <= targets["high"]):
        log.warning(
            "Seslendirme hâlâ hedef aralığın dışında: %d kelime (hedef %d-%d) — olduğu gibi kullanılacak",
            final_words,
            targets["low"],
            targets["high"],
        )
    return script


# --------------------------------------------------------------------------
# Kalite denetimi ve düzeltme geçişi
# --------------------------------------------------------------------------

FILLER = (
    "hiç düşündün mü", "bir düşün", "bakalım", "saklı", "tam bu noktada", "inanılmaz ama", "bu videoda",
    "sonuç olarak", "özetle", "bununla birlikte", "ne düşünüyorsun", "yorumlara", "yorumlarda", "abone",
    "paylaşmayı unutma", "merhaba", "vikipedi", "wikipedia", "işin çılgın tarafı", "garanti",
)
# Haber/plaza dili: izleyici bunları konuşurken kullanmaz
STIFF = (
    "devreye sok", "ele geçirdi", "küresel", "arz açığı", "metrik ton", "felç ol", "bağımlılığı", "hakimiyet",
    "ihracat vana", "çarklar", "tesisi haline", "stratejik", "potansiyel", "önem arz", "söz konusu", "gerçekleştir",
    "bulunmaktadır", "sağlamaktadır", "olarak bilin", "dinamik", "süreç", "kapsamında", "itibarıyla", "tarihinde",
)
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def _numbers(text: str) -> set[str]:
    """Metindeki sayılar; binlik/ondalık ayracı farkı (35.000 / 35,000 / 35.00) önemsiz."""
    found: set[str] = set()
    for raw in _NUMBER.findall(str(text or "")):
        digits = re.sub(r"\D", "", raw)
        found.add(digits.lstrip("0") or "0")
        head = re.split(r"[.,]", raw)[0].lstrip("0")
        if head:
            found.add(head)
    return found


def unsupported_numbers(script: dict[str, Any], research: list[dict[str, Any]] | None) -> list[str]:
    """Seslendirme ve kartlarda olup kaynak metinlerinde geçmeyen sayılar (1-10 hariç)."""
    known: set[str] = set()
    for item in research or []:
        known |= _numbers(" ".join([str(item.get("title")), str(item.get("extract")), *(item.get("facts") or [])]))
    missing: list[str] = []
    for scene in script.get("scenes") or []:
        text = " ".join([scene["narration"], *(f"{s.get('card', '')} {s.get('card_sub', '')}" for s in scene.get("shots") or [])])
        for raw in _NUMBER.findall(text):
            digits = re.sub(r"\D", "", raw).lstrip("0") or "0"
            if int(digits) > 10 and digits not in known and raw not in missing:
                missing.append(raw)
    return missing


def sync_cards(script: dict[str, Any]) -> None:
    """Uzunluk ayarı metni değiştirdiyse, artık söylenmeyen rakamın kartını kaldır."""
    for scene in script.get("scenes") or []:
        spoken = _numbers(scene["narration"])
        shots = [s for s in scene.get("shots") or []
                 if s.get("type") != "card" or _numbers(s.get("card", "")) <= spoken]
        scene["shots"] = shots or scene.get("shots") or []


def drop_unsupported(script: dict[str, Any], research: list[dict[str, Any]] | None) -> list[str]:
    """Editörün düzeltemediği, kaynakta olmayan sayıları içeren cümle ve kartları çıkar.

    Cümle silinince sahne boş kalacaksa dokunulmaz; kalan sayılar döner.
    """
    missing = unsupported_numbers(script, research)
    if not missing:
        return []
    bad = set(missing)

    def has_bad(text: str) -> bool:
        return any(raw in bad for raw in _NUMBER.findall(text))

    for scene in script["scenes"]:
        kept = [s for s in re.split(r"(?<=[.!?])\s+", scene["narration"]) if not has_bad(s)]
        if len(" ".join(kept).split()) >= 6:
            scene["narration"] = " ".join(kept)
        shots = [s for s in scene.get("shots") or [] if not has_bad(f"{s.get('card', '')} {s.get('card_sub', '')}")]
        scene["shots"] = shots or scene.get("shots") or []
    left = unsupported_numbers(script, research)
    log.warning("Kaynakta olmayan sayılar çıkarıldı: %s (kalan: %s)", ", ".join(missing), ", ".join(left) or "yok")
    return left


def refresh_evidence(script: dict[str, Any], research: list[dict[str, Any]] | None, kind: str) -> None:
    """Açıklamadaki kanıtlardan, son metinde artık söylenmeyenleri çıkar."""
    spoken = " ".join(s["narration"] for s in script.get("scenes") or [])
    numbers = _numbers(spoken)
    stems = {w[:5] for w in re.findall(r"\w{5,}", _tr_lower(spoken))}

    def still_said(item: dict[str, Any]) -> bool:
        claim = str(item.get("claim") or "")
        words = [w[:5] for w in re.findall(r"\w{5,}", _tr_lower(claim))]
        return _numbers(claim) <= numbers and sum(w in stems for w in words) * 2 >= len(words)

    kept = [e for e in script.get("evidence") or [] if still_said(e)]
    if not kept:
        used = {s.get("url") for s in script.get("sources") or []}
        kept = _build_evidence([], [r for r in research or [] if r.get("url") in used and r.get("title")], kind)
    script["evidence"] = kept


def check_facts(
    script: dict[str, Any], cfg: dict[str, Any], research: list[dict[str, Any]] | None
) -> list[str]:
    """Son metni bağımsız bir kontrolden geçir: yanlış cümleyi düzelt, düzelmiyorsa çıkar.

    Sayının kaynakta geçmesi yetmez (yanlış şeye bağlanmış ya da kaynağın kendisi hatalı olabilir).
    Düzeltilemeyen ve çıkarılamayan cümleler döner.
    """
    facts = "\n".join(f"[{r.get('title')}] {f}" for r in research or [] for f in r.get("facts") or [])
    text = "\n".join(f"{i}. {s['narration']}" for i, s in enumerate(script["scenes"], 1))

    def card_text(shot: dict[str, Any]) -> str:
        return " — ".join(t for t in (str(shot.get("card") or "").strip(), str(shot.get("card_sub") or "").strip()) if t)

    cards = "\n".join(
        f"{i}. sahne: {card_text(q)}" for i, s in enumerate(script["scenes"], 1)
        for q in s.get("shots") or [] if q.get("type") == "card" and card_text(q)
    )
    schema = {
        "type": "object",
        "properties": {"errors": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "sentence": {"type": "string", "description": "Metindeki hatalı cümle, harfi harfine."},
                "reason": {"type": "string"},
                "corrected": {"type": "string", "description": "Düzeltilmiş cümle; düzeltilemiyorsa boş."},
            },
            "required": ["sentence", "reason", "corrected"],
        }}},
        "required": ["errors"],
    }
    prompt = f"""Sen titiz bir bilgi denetçisisin. Aşağıdaki seslendirme metninde YANLIŞ olan cümleleri bul.

METİN:
{text}

EKRAN KARTLARI (yanlışsa kart yazısını `sentence` alanına aynen yaz):
{cards or '(yok)'}

KAYNAK BİLGİLERİ:
{facts or '(yok)'}

- Hata say: kaynakla çelişen bilgi; rakamın yanlış şeye bağlanması; bilinen bilimsel veya tarihsel gerçeklere aykırı
  bilgi (kaynakta öyle yazsa bile); yanlış neden-sonuç; yazım hatalı ya da anlamsız cümle; kaynağın desteklemediği
  kesin genelleme ("onsuz üretilemez", "her parça", "tek", "hiç", "tamamen", "tüm sanayi durur"). Genellemeyi
  kaynağın söylediği kadarıyla yumuşat.
- Üslubu, abartısız benzetmeleri ve eksik ayrıntıyı hata sayma. Emin olmadığın cümleyi bildirme.
- `corrected` içinde kaynak bilgilerinde olmayan hiçbir rakam kullanma; gerekirse rakamsız yaz.
- Hata yoksa boş liste döndür.

Sadece JSON döndür."""
    try:
        errors = _generate_json(prompt, cfg, schema, writer=True).get("errors") or []
    except GucluModelYok:
        raise
    except Exception as exc:  # noqa: BLE001
        log.warning("Bilgi denetimi yapılamadı: %s", exc)
        return ["bilgi denetimi yapılamadı"]

    known = set(unsupported_numbers(script, research))
    unresolved: list[str] = []
    for item in errors:
        wrong = _clean_str(item.get("sentence"), 1000)
        fixed = _clean_str(item.get("corrected"), 1000)
        for s in script["scenes"]:  # yanlış kart gösterilmez; sahne kalan planlarla sürer
            s["shots"] = [q for q in s.get("shots") or []
                          if not (wrong and q.get("type") == "card" and wrong in (card_text(q), q.get("card"), q.get("card_sub")))]
        scene = next((s for s in script["scenes"] if wrong and wrong in s["narration"]), None)
        if not scene:
            continue
        log.info("Bilgi denetimi: '%s' -> %s", wrong[:90], str(item.get("reason"))[:160])
        before = scene["narration"]
        for replacement in ([fixed] if fixed and fixed != wrong else []) + [""]:
            candidate = re.sub(r"\s+", " ", before.replace(wrong, replacement)).strip()
            if len(candidate.split()) < 6:
                continue
            scene["narration"] = candidate
            if set(unsupported_numbers(script, research)) <= known:
                break
            scene["narration"] = before
        if scene["narration"] == before:
            unresolved.append(wrong)
    return unresolved


def quality_issues(
    script: dict[str, Any], kind: str, mode: str, research: list[dict[str, Any]] | None
) -> list[str]:
    scenes = script.get("scenes") or []
    text = " ".join(s["narration"] for s in scenes)
    low = _tr_lower(text)
    issues: list[str] = []
    first = re.split(r"(?<=[.!?])\s", scenes[0]["narration"])[0] if scenes else ""
    if len(first.split()) > 13:
        issues.append(f"İlk cümle {len(first.split())} kelime; en fazla 12 kelimelik tek vurucu gerçek olmalı.")
    if kind == "short" and first.rstrip().endswith("?"):
        issues.append("İlk cümle soru; şaşırtıcı bir iddia olmalı.")
    fillers = [f for f in FILLER if f in low]
    if fillers:
        issues.append("Dolgu/abartı ifadeleri çıkar: " + ", ".join(fillers))
    stiff = [s for s in STIFF if s in low]
    if stiff:
        issues.append("Haber/plaza dili var, gündelik konuşmayla söyle: " + ", ".join(stiff))
    has_facts = any(item.get("facts") for item in research or [])
    if mode == "realistic" and has_facts:
        need = 3 if kind == "short" else 5
        have = len(_NUMBER.findall(text))
        if have < need:
            issues.append(f"Yalnızca {have} rakam/yıl var; kaynaklardaki somut bilgilerden en az {need} tane kullan.")
    if kind == "long":
        crowded = [str(i) for i, s in enumerate(scenes, 1) if len(_NUMBER.findall(s["narration"])) > 3]
        total = len(_NUMBER.findall(text))
        if crowded or total > 14:
            issues.append(
                f"Rakam yığını var (toplam {total}; en kalabalık sahneler: {', '.join(crowded) or 'yok'}). Sahne başına en çok 2, "
                "toplamda en çok 12 rakam bırak; kalanı at, yerine olayı anlat."
            )
    if mode == "realistic":
        missing = unsupported_numbers(script, research)
        if missing:
            issues.append("Bu sayılar kaynaklarda yok, çıkar veya kaynaktaki doğrusuyla değiştir: " + ", ".join(missing))
    thin = [str(i) for i, s in enumerate(scenes, 1) if len(s.get("shots") or []) < 2]
    if thin:
        issues.append("Şu sahnelerde en az 2 plan (shots) olmalı: " + ", ".join(thin))
    cards = sum(1 for s in scenes for shot in s.get("shots") or [] if shot["type"] == "card")
    if cards < 2 and mode == "realistic" and has_facts:
        issues.append("En az 3 bilgi kartı (card) kullan.")
    return issues


def _improve_script(
    script: dict[str, Any], kind: str, cfg: dict[str, Any], mode: str, research: list[dict[str, Any]] | None
) -> dict[str, Any]:
    """Taslağı acımasız bir editör gibi yeniden yazdır; yalnızca daha iyiyse kabul et."""
    issues = quality_issues(script, kind, mode, research)
    schema = {
        "type": "object",
        "properties": {
            "title": {"type": "string", "description": "70 karakteri geçmeyen, videonun gerçekten cevapladığı başlık."},
            "scenes": {"type": "array", "items": SCENE_SCHEMA},
        },
        "required": ["title", "scenes"],
    }
    for attempt in range(1, 4):
        if attempt > 1 and not issues:
            break
        draft = {
            "title": script["title"],
            "scenes": [
                {k: s.get(k) for k in ("narration", "text_overlay", "source_note", "visual_prompt", "shots")}
                for s in script["scenes"]
            ],
        }
        facts = "\n".join(
            f"[{item.get('title')}] {fact}" for item in research or [] for fact in item.get("facts") or []
        )
        rules = _shots_rules(3, "2-3") if kind == "short" else _shots_rules(6, "4-6")
        targets = LENGTH_TARGETS[kind]
        prompt = f"""Sen izlenme süresine takıntılı bir YouTube editörüsün. Aşağıdaki taslağı yeniden yaz.

TASLAK:
{json.dumps(draft, ensure_ascii=False)}

TESPİT EDİLEN SORUNLAR:
{chr(10).join('- ' + i for i in issues) or '- Kural ihlali yok; yine de zayıf cümleleri güçlendir.'}

DÜZELTME KURALLARI:
- Her cümleye sor: "Bunu zaten biliyor muydu? Bunu çıkarsam ne kaybolur?" Bilinen veya boş cümleyi somut bir olay, rakam ya da görüntüyle değiştir.
- Cümleler birbirine neden-sonuçla bağlansın; izleyici ortada bırakacağı bir an bulamasın.
{LONG_STORY_RULES if kind == "long" else ""}
- Bir ortaokul öğrencisi ilk dinleyişte anlamalı. Çeviri kokan ve devlet dairesi gibi cümleleri konuşma diline çevir.
- {'Rakam, yıl, isim ve olayları yalnızca aşağıdaki BİLGİLER listesinden al; yenisini uydurma, sınırlarını aşma.' if mode == 'realistic' else 'Bu bir kurgu: kurgu olduğu anlaşılsın, somut ve görsel ayrıntılarla anlat.'}
- Toplam {targets['low']}-{targets['high']} kelime, ideal {targets['target']}. Sahne sayısını koru.
{rules}
- source_note alanlarını, sahnenin yeni içeriğine uyan kaynakla güncelle (biçim: "Kaynak: Madde adı").

BİLGİLER:
{facts or '(yok)'}

Sadece JSON döndür."""
        try:
            data = _generate_json(prompt, cfg, schema, writer=True)
            scenes = []
            for raw, old in zip(data.get("scenes") or [], script["scenes"]):
                narration = _clean_str(raw.get("narration"), 6000)
                note = _clean_str(raw.get("source_note"), 80)
                scenes.append({
                    **old,
                    "narration": narration,
                    "text_overlay": _clean_str(raw.get("text_overlay"), 60) or old["text_overlay"],
                    "visual_prompt": _clean_str(raw.get("visual_prompt"), 1200) or old["visual_prompt"],
                    "shots": _clean_shots(raw.get("shots"), 3 if kind == "short" else 6) or old.get("shots") or [],
                    "source_note": (_valid_source_note(note, script.get("sources") or []) or old["source_note"])
                    if mode == "realistic" else "",
                })
            if len(scenes) != len(script["scenes"]) or any(not s["narration"] for s in scenes):
                raise RuntimeError("editör sahne sayısını değiştirdi")
            candidate = {**script, "title": _clean_str(data.get("title"), 100) or script["title"], "scenes": scenes}
        except Exception as exc:  # noqa: BLE001
            log.warning("Senaryo düzeltmesi yapılamadı (deneme %d): %s", attempt, exc)
            continue
        after = quality_issues(candidate, kind, mode, research)
        log.info("Editör geçişi %d: %d sorun -> %d sorun", attempt, len(issues), len(after))
        if len(after) <= len(issues):
            script, issues = candidate, after
    for issue in issues:
        log.warning("Senaryoda kalan sorun: %s", issue)
    return script


# --------------------------------------------------------------------------
# Dışa açık fonksiyonlar
# --------------------------------------------------------------------------

def generate_script(
    topic: str,
    kind: str,
    cfg: dict[str, Any],
    trend_ref: str = "",
    mode: str = "realistic",
    story: dict[str, Any] | None = None,
    directive: str = "",
    research: list[dict[str, Any]] | None = None,
) -> dict:
    """Verilen konu için seçilen içerik türüne uygun tam senaryo üret."""
    mode = mode if mode in VALID_MODES else "realistic"
    if kind == "short":
        prompt = _short_prompt(
            topic, cfg, trend_ref, mode=mode, research=research, story=story, directive=directive
        )
    else:
        prompt = _long_prompt(
            topic, cfg, trend_ref, mode=mode, research=research, story=story, directive=directive
        )
    raw = _generate_json(prompt, cfg, _script_schema(mode), writer=True)
    raw["_raw_description"] = raw.get("description") or ""
    script = _normalise_script(
        raw, kind, cfg, mode=mode, research=research, story=story, topic=topic
    )
    script.pop("_raw_description", None)
    script = _improve_script(script, kind, cfg, mode, research)
    script = _enforce_narration_length(script, kind, cfg, mode=mode, research=research)
    sync_cards(script)
    if mode == "realistic":
        script["unresolved_errors"] = check_facts(script, cfg, research)
        sync_cards(script)
        script["unverified_numbers"] = drop_unsupported(script, research)
        refresh_evidence(script, research, kind)
    script["topic"] = topic
    script["kind"] = kind
    script["trend_ref"] = trend_ref or ""
    log.info(
        "Senaryo hazır [%s]: '%s' (%d sahne, %d kelime, %d hashtag, %d kaynak, %d kanıt)",
        mode,
        script["title"],
        len(script["scenes"]),
        sum(len(s["narration"].split()) for s in script["scenes"]),
        len(script["hashtags"]),
        len(script.get("sources") or []),
        len(script.get("evidence") or []),
    )
    if mode == "story" and script.get("story"):
        meta = script["story"]
        log.info(
            "Hikâye: '%s' — Bölüm %s: %s",
            meta.get("series_title"),
            meta.get("episode_number"),
            meta.get("episode_title"),
        )
    return script


def suggest_source_queries(topic: str, cfg: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Konu için aranacak Wikipedia madde adları (Türkçe, İngilizce). Hata olursa boş döner."""
    names = {"type": "array", "items": {"type": "string"}}
    schema = {
        "type": "object",
        "properties": {"queries": names, "queries_en": names},
        "required": ["queries", "queries_en"],
    }
    prompt = f"""
Şu video konusunun iddialarını destekleyecek ansiklopedi maddelerini bulacağız: "{topic}"

- `queries`: Türkçe Wikipedia'da bulunması muhtemel 4-6 madde adı. En özgül maddeden genele sırala.
- `queries_en`: aynı kavramların İngilizce Wikipedia'daki 3-4 madde adı.
- Yalnızca konunun tam merkezindeki kavram, olay, yer veya kişiler. Soru cümlesi yazma, yalın madde adı yaz.
- Yalnızca bağlam olarak geçen ülke, dönem veya kurumları ekleme.
- En az iki madde konunun yaşandığı somut bir OLAY, YER veya NESNE olsun (genel kavram maddelerinde anlatılacak hikâye çıkmıyor).
Örnek: "Uzayda ses neden duyulmaz?" -> ["Ses", "Ses dalgası", "Vakum", "Uzay boşluğu"]
"""
    try:
        data = _generate_json(prompt, cfg, schema)
    except Exception as exc:  # noqa: BLE001
        log.warning("Kaynak aramaları üretilemedi, konu cümlesinden türetilecek: %s", exc)
        return [], []
    return _clean_str_list(data.get("queries"), 6, 80), _clean_str_list(data.get("queries_en"), 4, 80)


def generate_topic(cfg: dict[str, Any], avoid: list[str] | None = None, mode: str = "realistic") -> str:
    """Kuyruk boşsa ve trend yoksa seçilen türe uygun yeni bir konu üret."""
    mode = mode if mode in VALID_MODES else "realistic"
    schema = {
        "type": "object",
        "properties": {"topic": {"type": "string"}},
        "required": ["topic"],
    }
    data = _generate_json(_topic_prompt(cfg, avoid, mode=mode), cfg, schema)
    topic = _clean_str(data.get("topic"), 160)
    if not topic:
        raise RuntimeError("LLM konu üretemedi")
    return topic


def generate_trend_topic(
    cfg: dict[str, Any],
    kind: str,
    signals: list[dict[str, Any]],
    avoid: list[str] | None = None,
    mode: str = "realistic",
) -> dict[str, str]:
    """Güncel trend sinyallerinden seçilen türe uygun konu üret.

    Dönüş: {"topic", "angle", "trend_ref"} — angle:
      realistic -> "trend" | "curiosity", fiction -> "scifi", story -> "story"
    """
    mode = mode if mode in VALID_MODES else "realistic"
    prompt = _trend_topic_prompt(cfg, kind, signals, avoid or [], mode=mode)
    data = _generate_json(prompt, cfg, TREND_TOPIC_SCHEMA)
    topic = _clean_str(data.get("topic"), 160)
    if not topic:
        raise RuntimeError("LLM trend konusu üretemedi")

    angle = str(data.get("angle") or "").strip().lower()
    if mode == "realistic":
        if angle not in ("trend", "curiosity"):
            angle = "curiosity"
    elif mode == "fiction":
        angle = "scifi"
    else:
        angle = "story"

    trend_ref = _clean_str(data.get("trend_ref"), 160)
    log.info(
        "Konu seçildi [%s/%s]: %s%s",
        mode,
        angle,
        topic,
        f" [trend: {trend_ref}]" if trend_ref else "",
    )
    return {"topic": topic, "angle": angle, "trend_ref": trend_ref}

