import os
from datetime import datetime
from typing import Dict, List, Tuple

import gradio as gr
import numpy as np
import io
import wave

from voice_form import (
    find_templates,
    extract_placeholders,
    fill_docx,
    QUESTION_HINTS,
    transcribe,
)

TEMPLATES_DIR = "templates"
OUTPUTS_DIR = "outputs"


def list_all_placeholders(templates: List[str]) -> List[str]:
    placeholders = set()
    for path in templates:
        placeholders |= extract_placeholders(path)
    return sorted(placeholders)


def get_hint(placeholder: str) -> str:
    return QUESTION_HINTS.get(
        placeholder,
        f"{placeholder.replace('_',' ').title()} bilgisini söyleyin.",
    )


def write_wav_bytes(audio_tuple: Tuple[int, np.ndarray]) -> io.BytesIO:
    if audio_tuple is None:
        return io.BytesIO()
    sample_rate, data = audio_tuple
    # Ensure 2D shape (samples, channels)
    if data.ndim == 1:
        data = data[:, None]
    # Convert float [-1,1] to int16
    if data.dtype != np.int16:
        data_int16 = (np.clip(data, -1.0, 1.0) * 32767).astype(np.int16)
    else:
        data_int16 = data

    bio = io.BytesIO()
    with wave.open(bio, 'wb') as wf:
        wf.setnchannels(data_int16.shape[1])
        wf.setsampwidth(2)  # 16-bit
        wf.setframerate(sample_rate)
        wf.writeframes(data_int16.tobytes())
    bio.name = "audio.wav"
    bio.seek(0)
    return bio


def action_transcribe(audio: Tuple[int, np.ndarray]):
    if audio is None:
        return "", gr.update(value="Lütfen mikrofonla bir kayıt yapın.")
    try:
        wav_bytes = write_wav_bytes(audio)
        text = transcribe(wav_bytes)
        return text, gr.update(value="")
    except Exception as e:
        return "", gr.update(value=f"Transkripsiyon hatası: {e}")


def action_accept_next(current_index: int, placeholders: List[str], answers: Dict[str, str], text: str):
    if current_index < 0 or current_index >= len(placeholders):
        return current_index, answers, "", gr.update(value=None), gr.update(value="Tüm alanlar tamamlandı."), gr.update(visible=True)

    current_ph = placeholders[current_index]
    answers = dict(answers or {})
    answers[current_ph] = text or ""

    next_index = current_index + 1
    if next_index >= len(placeholders):
        # Done
        return next_index, answers, "", gr.update(value=None), gr.update(value="Tüm alanlar tamamlandı."), gr.update(visible=True)

    next_hint = get_hint(placeholders[next_index])
    return next_index, answers, "", gr.update(value=None), gr.update(value=f"— {next_hint}"), gr.update(visible=False)


def action_generate(templates: List[str], placeholders: List[str], answers: Dict[str, str]):
    if not templates:
        return [], gr.update(value="templates/ içinde .docx şablon bulunamadı."), gr.update(visible=False)

    missing = [ph for ph in placeholders if (answers or {}).get(ph, "") == ""]
    if missing:
        warn = "Uyarı: Bazı alanlar boş bırakıldı: " + ", ".join(missing)
    else:
        warn = ""

    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    outputs = []
    os.makedirs(OUTPUTS_DIR, exist_ok=True)
    for path in templates:
        out_name = os.path.splitext(os.path.basename(path))[0] + f"-filled-{ts}.docx"
        out_path = os.path.join(OUTPUTS_DIR, out_name)
        fill_docx(path, out_path, answers or {})
        outputs.append(out_path)

    return outputs, gr.update(value=(warn or "✅ Belgeler oluşturuldu.")), gr.update(visible=True)


def build_ui():
    templates = find_templates()
    placeholders = list_all_placeholders(templates) if templates else []

    with gr.Blocks(theme=gr.themes.Soft()) as demo:
        gr.Markdown("## Voice Form Kit — Web Arayüzü")
        gr.Markdown(
            "Bu arayüz, `templates/` klasöründeki DOCX şablonlardaki placeholder alanları sırayla mikrofonla doldurmanızı sağlar."
        )

        with gr.Row():
            template_info = gr.Markdown(value=("Bulunan şablonlar:\n" + "\n".join([f"- {os.path.basename(t)}" for t in templates])) if templates else "templates/ içinde şablon bulunamadı.")
            fields_info = gr.Markdown(value=("Alanlar:\n" + ", ".join(placeholders)) if placeholders else "")

        state_placeholders = gr.State(placeholders)
        state_index = gr.State(0)
        state_answers = gr.State({})
        state_templates = gr.State(templates)

        prompt_md = gr.Markdown(value=(f"— {get_hint(placeholders[0])}" if placeholders else "Şablon bekleniyor"))

        audio = gr.Audio(sources=["microphone"], type="numpy", label="Mikrofon Kaydı")
        trans_button = gr.Button("Transkribe Et")
        transcription = gr.Textbox(label="Algılanan Metin", lines=2)
        status_md = gr.Markdown(visible=False)

        with gr.Row():
            accept_button = gr.Button("Kabul Et ve İleri", variant="primary")
            reset_button = gr.Button("Tekrar Kaydet")

        generate_button = gr.Button("Belgeleri Oluştur", variant="primary")
        files_out = gr.Files(label="Oluşturulan Belgeler", file_count="multiple")

        # Wire events
        trans_button.click(
            fn=action_transcribe,
            inputs=[audio],
            outputs=[transcription, status_md],
        )

        accept_button.click(
            fn=action_accept_next,
            inputs=[state_index, state_placeholders, state_answers, transcription],
            outputs=[state_index, state_answers, transcription, audio, prompt_md, generate_button],
        )

        reset_button.click(
            fn=lambda: (gr.update(value=None), ""),
            inputs=None,
            outputs=[audio, transcription],
        )

        generate_button.click(
            fn=action_generate,
            inputs=[state_templates, state_placeholders, state_answers],
            outputs=[files_out, status_md, files_out],
        )

    return demo


if __name__ == "__main__":
    app = build_ui()
    app.launch(server_name="0.0.0.0", server_port=int(os.getenv("PORT", "7860")))