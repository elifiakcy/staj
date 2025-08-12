# Voice Form Kit (TR) — Placeholder'ları Sesle Doldur (Ek-1, Ek-2, Ek-3, Olay Tespit)

**Ne yapar?**
- `templates/` klasöründeki DOCX şablonlarını tarar
- Tüm `{placeholder}` alanlarını **dinamik** olarak listeler
- Sırayla **mikrofon** ile bu alanlar için ses kaydı alır (konuşursunuz)
- OpenAI Whisper (gpt-4o-mini-transcribe) ile metne çevirir
- Tüm şablonları doldurur → `outputs/` içine kaydeder

> İstediğin gibi *form gibi ama sesli*: Her placeholder **tek tek** sorulur; kullanıcı **metin değil ses** ile cevap verir.

## Kurulum

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

OpenAI anahtarını ayarla:
```bash
export OPENAI_API_KEY=sk-...   # Windows: set OPENAI_API_KEY=sk-...
```

(Opsiyonel) macOS'ta PortAudio:
```bash
brew install portaudio
```

## Şablonlar (yerine koy)
`templates/` klasörüne şu **placeholder'lı** dosyaları aynen bu adlarla koy:
- `İYBF-F029-_1-OLAY-TESPİT-TUTANAĞI kopyası.docx`
- `Ek-1-Tutanak (Disiplin) kopyası.docx`
- `Ek-2-Dilekçe (Disiplin) kopyası.docx`
- `Ek-3-Bölüm başkanlığı (Disiplin) kopyası.docx`

> Yeni placeholder eklerseniz, program otomatik algılar.

## Çalıştırma

```bash
python voice_form.py
```

Adımlar:
1) Program, `templates/` içindeki şablonları bulur ve placeholder'ları toplar.
2) Her bir alan için “Şimdi söyleyin: …” der, 5 sn kayıt alır (değiştir: `RECORD_SECONDS=7`).
3) Transkripti gösterir, isterseniz yeniden kaydedebilirsiniz.
4) Tüm cevaplar alınınca tüm belgeleri doldurur ve `outputs/`'a yazar.

## Notlar
- Soru metinleri Türkçedir; bilinen özel alanlar için daha açıklayıcı prompt’lar tanımlı (örn. `{olay_tarihi}`, `{derslik_ders}`, `{derslik_sinav}`, `{ogrenci_adi_soyadi}`, `{aciklama}`, `{kanit_1..3}`, `{diger}` vb.).
- Bilinmeyen herhangi bir placeholder için, adı okunaklı hale getirilip sorulur (örn. `sinav_saati_baslangic` → “Sınav saati baslangic”).