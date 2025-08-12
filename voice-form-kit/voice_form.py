# voice_form.py
import os, io, re, sys, time
from datetime import datetime
from glob import glob
from typing import Dict, List, Set

from docx import Document

# ------------ Ayarlar ------------
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
RECORD_SECONDS = int(os.getenv("RECORD_SECONDS", "5"))
SAMPLE_RATE = 16000
CHANNELS = 1

TEMPLATES_DIR = "templates"
OUTPUTS_DIR = "outputs"

# OpenAI client (>=1.0 sdk)
try:
    from openai import OpenAI
    client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None
except Exception as e:
    client = None

# Placeholder uyarınca açıklayıcı soru metinleri
QUESTION_HINTS = {
    "olay_tarihi": "Kullanıcıdan aldığın Olay tarihi bilgisini söyleyin (örn. 12 Mayıs 2025 veya bugün).",
    "olay_saati": "Kullanıcıdan aldığın Olay saati bilgisini söyleyin (örn. 12:30).",
    "derslik_ders": "Kullanıcıdan aldığın Derslik bilgisini söyleyin (örn. B blok 205).",
    "derslik_sinav": "Kullanıcıdan aldığın Sınav/Ders bilgisi (örn. İşletme Finansı).",
    "diger": "Varsa diğer bilgi (ek açıklama/özel not).",
    "ogrenci_adi_soyadi": "Kullanıcıdan aldığın Öğrenci Adı-Soyadı bilgisini söyleyin (örn. Zeynep Yılmaz).",
    "aciklama": "Kullanıcıdan aldığın Olay açıklamasını söyleyin.",
    "kanit_1": "Olay açıklamasına göre anladığınız Kanıt (1) bilgisini söyleyin (örn. telefon ekran görüntüsü).",
    "kanit_2": "Kanıt (2) varsa söyleyin (boş bırakmak için sessiz olun).",
    "kanit_3": "Kanıt (3) varsa söyleyin (boş bırakmak için sessiz olun).",
}

def find_templates() -> List[str]:
    pats = [
        os.path.join(TEMPLATES_DIR, "*.docx"),
    ]
    files = []
    for p in pats:
        files.extend(glob(p))
    return sorted(files)

PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z0-9_]+)\}")

def extract_placeholders(docx_path: str) -> Set[str]:
    doc = Document(docx_path)
    found = set()
    for p in doc.paragraphs:
        for m in PLACEHOLDER_RE.finditer(p.text):
            found.add(m.group(1))
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                for m in PLACEHOLDER_RE.finditer(cell.text):
                    found.add(m.group(1))
    return found

def record_wav(seconds=RECORD_SECONDS, fs=SAMPLE_RATE, channels=CHANNELS):
    # Lazy imports to avoid hard dependency when used from web UI
    import sounddevice as sd  # type: ignore
    from scipy.io.wavfile import write as wavwrite  # type: ignore

    print(f"🎤 {seconds} sn kayıt başlıyor... Konuşun.")
    data = sd.rec(int(seconds * fs), samplerate=fs, channels=channels, dtype='int16')
    sd.wait()
    bio = io.BytesIO()
    wavwrite(bio, fs, data)
    bio.name = "audio.wav"
    bio.seek(0)
    return bio

def transcribe(file_like) -> str:
    if not client:
        raise RuntimeError("OPENAI_API_KEY ayarlı değil veya OpenAI SDK bulunamadı.")
    resp = client.audio.transcriptions.create(
        model="gpt-4o-mini-transcribe",
        file=file_like
    )
    return (resp.text or "").strip()

def ask_for_field(placeholder: str) -> str:
    hint = QUESTION_HINTS.get(placeholder, f"{placeholder.replace('_',' ').title()} bilgisini söyleyin.")
    print(f"\n— {hint}")
    while True:
        audio = record_wav()
        try:
            text = transcribe(audio)
        except Exception as e:
            print(f"Transkripsiyon hatası: {e}")
            text = ""
        print(f"➡️ Algılanan: “{text}”")
        again = input("Kabul ediyor musunuz? (Enter=Evet, n=Yeniden kaydet) ").strip().lower()
        if again != "n":
            return text

def fill_docx(template_path: str, output_path: str, mapping: Dict[str,str]):
    doc = Document(template_path)

    def replace_all(txt: str) -> str:
        if not txt: return txt
        out = txt
        for k, v in mapping.items():
            out = out.replace("{"+k+"}", v if v is not None else "")
        return out

    for p in doc.paragraphs:
        p.text = replace_all(p.text)

    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                cell.text = replace_all(cell.text)

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    doc.save(output_path)

def main():
    print("== Voice Form Kit ==")
    tpls = find_templates()
    if not tpls:
        print("templates/ içinde .docx şablon bulunamadı. Lütfen dosyaları ekleyin.")
        sys.exit(1)

    print("Bulunan şablonlar:")
    for p in tpls:
        print(" -", os.path.basename(p))

    # Tüm placeholder'ları topla (tekrarsız)
    all_ph = set()
    per_tpl = {}
    for p in tpls:
        ph = extract_placeholders(p)
        per_tpl[p] = ph
        all_ph |= ph

    print("\nToplam placeholder sayısı:", len(all_ph))
    print("Alanlar:", ", ".join(sorted(all_ph)))

    # Her placeholder için sesle değer al
    answers: Dict[str,str] = {}
    for name in sorted(all_ph):
        val = ask_for_field(name)
        answers[name] = val

    # Tüm şablonları doldur
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    outputs = []
    for p in tpls:
        out_name = os.path.splitext(os.path.basename(p))[0] + f"-filled-{ts}.docx"
        out_path = os.path.join(OUTPUTS_DIR, out_name)
        fill_docx(p, out_path, answers)
        outputs.append(out_path)

    print("\n✅ Tamam! Oluşturulan belgeler:")
    for o in outputs:
        print("  →", o)

if __name__ == "__main__":
    main()