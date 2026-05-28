import streamlit as st
import tempfile
import os
from openai import OpenAI
from fpdf import FPDF
from datetime import datetime

# Page config
st.set_page_config(
    page_title="SAA Module 01 - Audio AI",
    page_icon=":microphone:",
    layout="centered"
)

st.title("SAA Module 01 - Audio AI")
st.caption("Upload an audio file -> Transcribe -> Summarize -> Export PDF")

# Sidebar: API Key
with st.sidebar:
    st.header("Settings")
    api_key = st.text_input(
        "OpenAI API Key",
        type="password",
        placeholder="sk-proj-...",
        help="Paste your OpenAI API key here. It is never stored."
    )
    st.caption("Your key is used only during this session and never saved.")
    st.divider()
    st.markdown("**Summary language**")
    lang = st.selectbox(
        "Output language",
        ["English", "Chinese (Simplified)", "Chinese (Traditional)"],
        index=0
    )

# Main area
uploaded_file = st.file_uploader(
    "Upload audio file",
    type=["m4a", "mp3", "wav", "mp4", "webm", "ogg"],
    help="Supports iPhone Voice Memos (.m4a), MP3, WAV, and more. Max 25MB."
)

if uploaded_file:
    st.audio(uploaded_file, format=uploaded_file.type)
    st.info("File: {} ({} MB)".format(
        uploaded_file.name,
        round(uploaded_file.size / 1024 / 1024, 2)
    ))

st.divider()

run_btn = st.button("Transcribe & Summarize", type="primary", use_container_width=True)

# Processing
if run_btn:
    if not api_key:
        st.error("Please enter your OpenAI API Key in the sidebar.")
        st.stop()
    if not uploaded_file:
        st.error("Please upload an audio file first.")
        st.stop()

    client = OpenAI(api_key=api_key)

    # Step 1 - Transcription
    with st.spinner("Step 1/2 - Transcribing audio with Whisper..."):
        suffix = "." + uploaded_file.name.split(".")[-1]
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(uploaded_file.read())
            tmp_path = tmp.name
        try:
            with open(tmp_path, "rb") as audio_file:
                transcript_obj = client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file,
                    response_format="text"
                )
            transcript = transcript_obj
        except Exception as e:
            st.error("Transcription failed: {}".format(e))
            os.unlink(tmp_path)
            st.stop()
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    st.success("Transcription complete")

    with st.expander("Full Transcript", expanded=False):
        st.text_area("Transcript", transcript, height=200, label_visibility="collapsed")

    # Step 2 - Summarize
    lang_instruction = {
        "English": "Please respond in English.",
        "Chinese (Simplified)": "Please respond in Simplified Chinese.",
        "Chinese (Traditional)": "Please respond in Traditional Chinese."
    }[lang]

    summary_prompt = (
        "You are an expert meeting analyst. Analyze the following transcript and provide:\n\n"
        "1. Summary (3-5 sentences capturing the key points)\n"
        "2. Key Topics (bullet list of main topics discussed)\n"
        "3. Action Items (bullet list of tasks, decisions, or follow-ups)\n"
        "4. Key Quotes (1-2 notable quotes from the transcript, if any)\n\n"
        + lang_instruction + "\n\nTranscript:\n" + transcript
    )

    with st.spinner("Step 2/2 - Generating summary with GPT..."):
        try:
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": summary_prompt}],
                temperature=0.3
            )
            summary = response.choices[0].message.content
        except Exception as e:
            st.error("Summarization failed: {}".format(e))
            st.stop()

    st.success("Summary complete")

    # Display results
    st.subheader("Summary & Action Items")
    st.markdown(summary)
    st.divider()

    # PDF Export
    def sanitize_for_pdf(text):
        # Replace Unicode characters that latin-1 font cannot render
        # Using code points to avoid any encoding issues in source file
        replacements = {
            '“': '"',   # left double quotation mark
            '”': '"',   # right double quotation mark
            '‘': "'",   # left single quotation mark
            '’': "'",   # right single quotation mark
            '•': '-',   # bullet point
            '–': '-',   # en dash
            '—': '-',   # em dash
            '…': '...',  # ellipsis
            'â': '',    # common mojibake artifact
            '': '',
            '': '',
            '**': '',
            '__': '',
        }
        for char, replacement in replacements.items():
            text = text.replace(char, replacement)
        # Final safety: encode to latin-1, replacing any remaining unknowns
        text = text.encode('latin-1', errors='replace').decode('latin-1')
        # Break very long words to prevent layout crash
        words = text.split(' ')
        broken = []
        for w in words:
            while len(w) > 60:
                broken.append(w[:60])
                w = w[60:]
            broken.append(w)
        return ' '.join(broken)

    def create_pdf(filename, transcript_text, summary_text):
        pdf = FPDF()
        pdf.add_page()
        pdf.set_margins(10, 10, 10)

        # Title
        pdf.set_font("Helvetica", "B", 16)
        pdf.set_text_color(26, 58, 92)
        pdf.cell(190, 10, "SAA Module 01 - Audio AI Report", ln=True, align="C")

        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(100, 100, 100)
        ts = datetime.now().strftime("%Y-%m-%d %H:%M")
        pdf.cell(190, 6, "File: {}   |   Generated: {}".format(filename, ts), ln=True, align="C")
        pdf.ln(4)
        pdf.set_draw_color(26, 58, 92)
        pdf.set_line_width(0.5)
        pdf.line(10, pdf.get_y(), 200, pdf.get_y())
        pdf.ln(6)

        # Summary section
        pdf.set_font("Helvetica", "B", 13)
        pdf.set_text_color(26, 58, 92)
        pdf.cell(190, 8, "Summary & Action Items", ln=True)
        pdf.ln(2)
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(40, 40, 40)

        clean_summary = sanitize_for_pdf(summary_text)
        for line in clean_summary.split("\n"):
            pdf.set_x(10)
            if line.startswith("# ") or line.startswith("## ") or line.startswith("### "):
                pdf.set_font("Helvetica", "B", 11)
                pdf.multi_cell(190, 7, line.lstrip("# "))
                pdf.set_font("Helvetica", "", 10)
            elif line.strip():
                pdf.multi_cell(190, 6, line)
            else:
                pdf.ln(3)

        pdf.ln(4)
        pdf.set_draw_color(200, 200, 200)
        pdf.line(10, pdf.get_y(), 200, pdf.get_y())
        pdf.ln(6)

        # Transcript section
        pdf.set_font("Helvetica", "B", 13)
        pdf.set_text_color(26, 58, 92)
        pdf.cell(190, 8, "Full Transcript", ln=True)
        pdf.ln(2)
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(60, 60, 60)
        pdf.set_x(10)
        pdf.multi_cell(190, 5, sanitize_for_pdf(transcript_text))

        return bytes(pdf.output(dest="S"))

    pdf_bytes = create_pdf(uploaded_file.name, transcript, summary)
    ts_str = datetime.now().strftime("%Y%m%d-%H%M")
    pdf_filename = "CLA-{}-AudioAI-Report.pdf".format(ts_str)

    st.download_button(
        label="Download PDF Report",
        data=pdf_bytes,
        file_name=pdf_filename,
        mime="application/pdf",
        use_container_width=True
    )
