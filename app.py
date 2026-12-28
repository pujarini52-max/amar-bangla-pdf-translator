import io
import os
import re
import time
import subprocess
import tempfile
from pathlib import Path

import fitz
import pytesseract
import requests
import streamlit as st
from PIL import Image
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

st.set_page_config(page_title="আমার বাংলা PDF Translator", page_icon="📚", layout="centered")

st.markdown("""
<style>
.main .block-container {max-width: 820px; padding-top: 2rem;}
.hero {text-align:center; padding: 1.4rem 1rem; border-radius: 18px;
       background: linear-gradient(135deg,#eaf4ff,#f8efff); margin-bottom: 1rem;}
.hero h1 {margin:0; color:#183b63;}
.hero p {margin:.4rem 0 0; color:#526579;}
.stButton>button {width:100%; border-radius:12px; min-height:3rem; font-weight:650;}
</style>
<div class="hero">
<h1>📚 আমার বাংলা PDF Translator</h1>
<p>সম্পূর্ণ বই • পৃষ্ঠা ধরে অনুবাদ • বাংলা PDF</p>
</div>
""", unsafe_allow_html=True)

st.write("হিন্দি বা ইংরেজি PDF আপলোড করো। প্রতিটি পৃষ্ঠার লেখা ধারাবাহিকভাবে বাংলায় অনুবাদ করে নতুন PDF বানানো হবে।")
st.info("গুরুত্বপূর্ণ: অনুবাদের জন্য Google Gemini API key প্রয়োজন। বড় PDF পৃষ্ঠা ধরে প্রসেস হয়। স্ক্যান করা PDF-এ OCR ব্যবহার করা হবে।")

with st.expander("API key কোথা থেকে পাব?", expanded=False):
    st.markdown("Google AI Studio থেকে Gemini API key তৈরি করে নিচের ঘরে দাও: https://aistudio.google.com/app/apikey\n\nKey এই অ্যাপের সার্ভারে স্থায়ীভাবে সংরক্ষণ করা হয় না; শুধু এই কাজের অনুরোধে ব্যবহার হয়।")

api_key = st.text_input("Gemini API key", type="password", placeholder="এখানে API key পেস্ট করো")
uploaded = st.file_uploader("তোমার PDF বই নির্বাচন করো", type=["pdf"])
source_lang = st.selectbox("মূল ভাষা", ["Auto Detect", "Hindi", "English"])
ocr_mode = st.selectbox("স্ক্যান করা পৃষ্ঠা", ["প্রয়োজনে স্বয়ংক্রিয় OCR", "সব পৃষ্ঠায় OCR"])
st.caption("সমর্থিত: সাধারণ text PDF এবং স্ক্যান/ছবির PDF। পাসওয়ার্ড-সুরক্ষিত PDF আগে আনলক করতে হবে।")

def extract_page_text(page, force_ocr=False):
    text = page.get_text("text", sort=True).strip()
    # Scanned pages commonly contain little or no extractable text.
    if force_ocr or len(re.sub(r"\s+", "", text)) < 35:
        pix = page.get_pixmap(matrix=fitz.Matrix(2.2, 2.2), alpha=False)
        image = Image.open(io.BytesIO(pix.tobytes("png")))
        try:
            ocr = pytesseract.image_to_string(image, lang="hin+eng")
        except Exception:
            ocr = pytesseract.image_to_string(image, lang="eng")
        if len(ocr.strip()) > len(text):
            text = ocr.strip()
    return text

def split_text(text, limit=6500):
    # Keep paragraph boundaries where possible; do not intentionally discard any text.
    paras = re.split(r"(\n\s*\n)", text)
    chunks, current = [], ""
    for part in paras:
        if len(current) + len(part) <= limit:
            current += part
        else:
            if current.strip():
                chunks.append(current)
            if len(part) <= limit:
                current = part
            else:
                # Hard-split unusually long blocks without dropping characters.
                for i in range(0, len(part), limit):
                    piece = part[i:i+limit]
                    if len(piece) == limit:
                        chunks.append(piece)
                    else:
                        current = piece
                if len(part) % limit == 0:
                    current = ""
    if current.strip():
        chunks.append(current)
    return chunks

def gemini_translate(text, key, source):
    if not text.strip():
        return "[এই পৃষ্ঠায় পাঠযোগ্য লেখা পাওয়া যায়নি। মূল PDF-এর পৃষ্ঠাটি পরীক্ষা করুন।]"
    source_instruction = {
        "Hindi": "The source language is Hindi.",
        "English": "The source language is English.",
        "Auto Detect": "Detect whether the source is Hindi or English."
    }[source]
    prompt = f"""Translate the complete text below into natural, accurate Bengali.
{source_instruction}
Strict rules:
- Translate every sentence, heading, label, note, list item and number-bearing phrase.
- Do not summarize, shorten, omit, explain, add facts, or rearrange the order.
- Preserve paragraph breaks, headings, list numbering, equations and references as closely as possible.
- Keep names, dates, measurements and technical terms accurate; use Bengali script for ordinary prose.
- Return only the Bengali translation, with no introduction or commentary.

TEXT TO TRANSLATE:
{text}"""
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
    response = requests.post(
        url,
        params={"key": key},
        json={"contents": [{"parts": [{"text": prompt}]}],
              "generationConfig": {"temperature": 0.1}},
        timeout=180
    )
    if response.status_code != 200:
        raise RuntimeError(f"Translation API error ({response.status_code}): {response.text[:500]}")
    data = response.json()
    return data["candidates"][0]["content"]["parts"][0]["text"].strip()

def set_run_font(run, font_name="Lohit Bengali", size=11, bold=False):
    run.font.name = font_name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), font_name)
    run._element.rPr.rFonts.set(qn("w:cs"), font_name)
    run.font.size = Pt(size)
    run.bold = bold

def create_docx(translated_pages, output_path):
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = Inches(0.65)
    sec.bottom_margin = Inches(0.65)
    sec.left_margin = Inches(0.75)
    sec.right_margin = Inches(0.75)
    normal = doc.styles["Normal"]
    normal.font.name = "Lohit Bengali"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Lohit Bengali")
    normal._element.rPr.rFonts.set(qn("w:cs"), "Lohit Bengali")
    normal.font.size = Pt(11)

    for idx, text in enumerate(translated_pages, start=1):
        if idx > 1:
            doc.add_page_break()
        heading = doc.add_paragraph()
        heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = heading.add_run(f"মূল বইয়ের পৃষ্ঠা {idx}")
        set_run_font(r, size=10, bold=True)
        r.font.color.rgb = RGBColor(100, 100, 100)

        for block in re.split(r"\n\s*\n", text):
            block = block.strip()
            if not block:
                continue
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.line_spacing = 1.15
            # Preserve line breaks inside lists and structured text.
            lines = block.splitlines()
            for line_no, line in enumerate(lines):
                if line_no:
                    p.add_run().add_break()
                run = p.add_run(line)
                set_run_font(run, size=11)
    doc.save(output_path)

def convert_docx_to_pdf(docx_path, pdf_path):
    outdir = str(Path(pdf_path).parent)
    result = subprocess.run(
        ["libreoffice", "--headless", "--convert-to", "pdf", "--outdir", outdir, str(docx_path)],
        capture_output=True, text=True, timeout=240
    )
    generated = Path(outdir) / (Path(docx_path).stem + ".pdf")
    if result.returncode != 0 or not generated.exists():
        raise RuntimeError("PDF তৈরি করা যায়নি। " + (result.stderr or result.stdout)[-700:])
    if generated != Path(pdf_path):
        generated.replace(pdf_path)

if uploaded:
    st.write(f"**ফাইল:** {uploaded.name}  ·  **সাইজ:** {uploaded.size / (1024*1024):.1f} MB")
    if st.button("বাংলা PDF তৈরি করুন", type="primary", disabled=not api_key):
        if not api_key.strip():
            st.error("প্রথমে Gemini API key দাও।")
            st.stop()
        with st.spinner("PDF পড়া ও পৃষ্ঠা গণনা করা হচ্ছে..."):
            try:
                pdf_bytes = uploaded.getvalue()
                source_doc = fitz.open(stream=pdf_bytes, filetype="pdf")
                page_count = source_doc.page_count
                if page_count == 0:
                    st.error("PDF-এ কোনো পৃষ্ঠা পাওয়া যায়নি।")
                    st.stop()
                st.write(f"মোট পৃষ্ঠা: **{page_count}**")
                translated_pages = []
                progress = st.progress(0)
                status = st.empty()
                for i, page in enumerate(source_doc):
                    status.write(f"পৃষ্ঠা {i+1}/{page_count} পড়া হচ্ছে এবং অনুবাদ হচ্ছে...")
                    original = extract_page_text(page, force_ocr=(ocr_mode == "সব পৃষ্ঠায় OCR"))
                    if not original.strip():
                        translated = "[এই পৃষ্ঠায় OCR-এর মাধ্যমেও পাঠযোগ্য লেখা পাওয়া যায়নি। অনুগ্রহ করে মূল পৃষ্ঠা পরীক্ষা করুন।]"
                    else:
                        chunks = split_text(original)
                        translated_chunks = []
                        for chunk in chunks:
                            translated_chunks.append(gemini_translate(chunk, api_key.strip(), source_lang))
                            time.sleep(0.15)
                        translated = "\n\n".join(translated_chunks)
                    translated_pages.append(translated)
                    progress.progress((i + 1) / page_count)
                source_doc.close()

                with tempfile.TemporaryDirectory() as tmp:
                    docx_path = str(Path(tmp) / "Bangla_Translated_Book.docx")
                    pdf_path = str(Path(tmp) / "Bangla_Translated_Book.pdf")
                    status.write("বাংলা PDF সাজানো হচ্ছে...")
                    create_docx(translated_pages, docx_path)
                    convert_docx_to_pdf(docx_path, pdf_path)
                    final_bytes = Path(pdf_path).read_bytes()

                st.success(f"অনুবাদ সম্পন্ন: {page_count}টি মূল পৃষ্ঠা প্রসেস করা হয়েছে।")
                st.warning("OCR-এ ভুল পড়া বা API-র অনুবাদ-ভুল থাকতে পারে। পরীক্ষার আগে মূল PDF-এর সঙ্গে মিলিয়ে নেবে। কোনো পৃষ্ঠায় লেখা শনাক্ত না হলে সেটি ফলাফলে স্পষ্টভাবে চিহ্নিত থাকবে।")
                st.download_button(
                    "বাংলা PDF ডাউনলোড করো",
                    data=final_bytes,
                    file_name=Path(uploaded.name).stem + "_বাংলা.pdf",
                    mime="application/pdf",
                    type="primary"
                )
            except Exception as e:
                st.error(f"কাজটি সম্পন্ন করা যায়নি: {e}")
                st.caption("API key, ইন্টারনেট সংযোগ, PDF-এর অবস্থা এবং সার্ভারের OCR/PDF সফটওয়্যার পরীক্ষা করো।")
else:
    st.caption("শুরু করতে উপরে একটি PDF ফাইল নির্বাচন করো।")
