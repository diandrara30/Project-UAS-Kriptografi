import streamlit as st
import numpy as np
from PIL import Image
from Crypto.Cipher import ChaCha20
from Crypto.Random import get_random_bytes
import matplotlib.pyplot as plt
import hashlib
import base64
import wave
import io
import time

# ==========================================
# KONFIGURASI HALAMAN & CUSTOM CSS
# ==========================================
st.set_page_config(
    page_title="CryptoStego Suite",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&family=Space+Grotesk:wght@500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
    color: #F1F5F9;
}
h1, h2, h3, h4 {
    font-family: 'Space Grotesk', sans-serif !important;
    letter-spacing: -0.02em;
    color: #F1F5F9 !important;
}
code, pre, .stCode {
    font-family: 'JetBrains Mono', monospace !important;
}
[data-testid="stSidebar"] {
    background-color: #111C2E;
    border-right: 1px solid #263449;
}
[data-testid="stMetric"] {
    background-color: #17243A;
    border: 1px solid #263449;
    padding: 14px 16px;
    border-radius: 6px;
}
[data-testid="stMetricLabel"] {
    color: #94A3B8 !important;
    font-size: 0.85rem !important;
}
.stButton > button[kind="primary"] {
    background-color: #26C6DA;
    color: #0B1120;
    font-weight: 600;
    border: none;
    border-radius: 4px;
}
.stButton > button[kind="primary"]:hover {
    background-color: #1FB2C4;
    color: #0B1120;
}
.section-label {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: #26C6DA;
    margin-bottom: 4px;
}
.muted-text {
    color: #94A3B8;
    font-size: 0.92rem;
}
.divider-line {
    border-top: 1px solid #263449;
    margin: 1.5rem 0;
}
</style>
""", unsafe_allow_html=True)

DELIMITER = "<<<END>>>"

# ==========================================
# FUNGSI KRIPTOGRAFI, STEGANOGRAFI & METRIK
# ==========================================
def hitung_entropy(img_array):
    hist, _ = np.histogram(img_array.flatten(), bins=256, range=(0, 256))
    prob = hist / hist.sum()
    prob = prob[prob > 0]
    return -np.sum(prob * np.log2(prob))

def hitung_mse_psnr(img1, img2):
    mse = np.mean((img1.astype(np.float64) - img2.astype(np.float64)) ** 2)
    if mse == 0:
        return 0.0, float('inf')
    psnr = 10 * np.log10((255.0 ** 2) / mse)
    return mse, psnr

def plot_histogram(img_array, title):
    fig, ax = plt.subplots(figsize=(5.5, 2.6))
    fig.patch.set_facecolor('#111C2E')
    ax.set_facecolor('#0B1120')
    ax.hist(img_array.flatten(), bins=256, range=(0, 256), color='#26C6DA', alpha=0.85)
    ax.set_title(title, color='#F1F5F9', fontsize=9.5, pad=8)
    ax.set_xlabel("Nilai Piksel (0-255)", color='#94A3B8', fontsize=8)
    ax.set_ylabel("Frekuensi", color='#94A3B8', fontsize=8)
    ax.tick_params(colors='#94A3B8', labelsize=8)
    for spine in ax.spines.values():
        spine.set_edgecolor('#263449')
    plt.tight_layout()
    return fig

def teks_ke_biner(teks):
    return ''.join(format(ord(c), '08b') for c in teks)

def sisipkan_lsb_gambar(img_array, pesan):
    bit_pesan = teks_ke_biner(pesan + DELIMITER)
    flat_img = img_array.flatten().copy()
    if len(bit_pesan) > len(flat_img):
        raise ValueError("Pesan melebihi kapasitas piksel gambar.")
    for i in range(len(bit_pesan)):
        flat_img[i] = (flat_img[i] & 0xFE) | int(bit_pesan[i])
    return flat_img.reshape(img_array.shape)

def ekstrak_lsb_gambar(img_array):
    flat_img = img_array.flatten()
    bits = []
    hasil = ""
    for val in flat_img:
        bits.append(str(val & 1))
        if len(bits) == 8:
            hasil += chr(int(''.join(bits), 2))
            bits = []
            if hasil.endswith(DELIMITER):
                return hasil[:-len(DELIMITER)]
    return None

def sisipkan_lsb_audio(audio_bytes, pesan):
    with wave.open(io.BytesIO(audio_bytes), 'rb') as song:
        params = song.getparams()
        frame_bytes = bytearray(list(song.readframes(song.getnframes())))
    bit_pesan = teks_ke_biner(pesan + DELIMITER)
    if len(bit_pesan) > len(frame_bytes):
        raise ValueError("Pesan melebihi kapasitas sampel audio WAV.")
    for i in range(len(bit_pesan)):
        frame_bytes[i] = (frame_bytes[i] & 254) | int(bit_pesan[i])
    out_buf = io.BytesIO()
    with wave.open(out_buf, 'wb') as out_song:
        out_song.setparams(params)
        out_song.writeframes(bytes(frame_bytes))
    return out_buf.getvalue()

def ekstrak_lsb_audio(audio_bytes):
    with wave.open(io.BytesIO(audio_bytes), 'rb') as song:
        frame_bytes = bytearray(list(song.readframes(song.getnframes())))
    bits = []
    hasil = ""
    for b in frame_bytes:
        bits.append(str(b & 1))
        if len(bits) == 8:
            hasil += chr(int(''.join(bits), 2))
            bits = []
            if hasil.endswith(DELIMITER):
                return hasil[:-len(DELIMITER)]
    return None

# ==========================================
# NAVIGASI SIDEBAR
# ==========================================
with st.sidebar:
    st.markdown("### CryptoStego Suite")
    st.markdown('<div class="muted-text">Research & Experimental Platform</div>', unsafe_allow_html=True)
    st.markdown('<div class="divider-line"></div>', unsafe_allow_html=True)

    menu = st.radio(
        "NAVIGASI MODUL",
        [
            "Overview",
            "Image Encryption (ChaCha20)",
            "Text Encryption (ChaCha20)",
            "Integrity Checker (SHA-256)",
            "Image Steganography (LSB)",
            "Audio Steganography (WAV)",
            "Hybrid Security (ChaCha20 + LSB)"
        ],
        label_visibility="visible"
    )
    st.markdown('<div class="divider-line"></div>', unsafe_allow_html=True)
    st.markdown('<div class="muted-text">Universitas Malikussaleh<br>UAS Kriptografi & Steganografi</div>', unsafe_allow_html=True)

# ==========================================
# 0. OVERVIEW
# ==========================================
if menu == "Overview":
    st.markdown('<div class="section-label">PLATFORM OVERVIEW</div>', unsafe_allow_html=True)
    st.title("Cryptography & Steganography Research Laboratory")
    st.markdown(
        '<p class="muted-text">Platform terpadu untuk eksperimen enkripsi stream cipher ChaCha20, '
        'verifikasi integritas SHA-256, serta penyembunyian data berbasis Least Significant Bit (LSB) pada media citra dan audio.</p>',
        unsafe_allow_html=True
    )
    st.markdown('<div class="divider-line"></div>', unsafe_allow_html=True)

    c1, c2 = st.columns([1.4, 1])
    with c1:
        st.subheader("Arsitektur Modul")
        st.markdown("""
        **1. Kriptografi (Data Confidentiality & Integrity)**
        * **Image Encryption (ChaCha20):** Mengenkripsi matriks piksel citra menggunakan kunci 256-bit dan nonce 96-bit, dilengkapi analisis Histogram, Shannon Entropy, MSE, PSNR, dan waktu eksekusi.
        * **Text Encryption (ChaCha20):** Enkripsi dan dekripsi pesan teks dengan dukungan format keluaran Hexadecimal dan Base64.
        * **Integrity Checker (SHA-256):** Pembangkitan nilai hash dan verifikasi keutuhan data untuk teks maupun berkas digital.

        **2. Steganografi (Information Hiding)**
        * **Image Steganography (LSB):** Penyisipan dan ekstraksi pesan teks ke dalam bit paling tidak signifikan pada citra PNG disertai evaluasi kualitas visual (PSNR/MSE).
        * **Audio Steganography (LSB WAV):** Penyisipan pesan teks ke dalam berkas audio tidak terkompresi (.wav).

        **3. Keamanan Ganda (Hybrid Security)**
        * **ChaCha20 + LSB:** Mengenkripsi plaintext terlebih dahulu menjadi ciphertext, kemudian menyembunyikannya ke dalam piksel citra PNG.
        """)
    with c2:
        st.subheader("Tim Pengembang")
        st.markdown("""
        **Anggota Kelompok**  
        Diandra Ramadhina - 240170105
        
        Lili Mahara  - 240170120
        
        Afni Zahara  - 240170046
        
        Puan Rahmatunnisa - 230170127

        **Institusi**  
        Universitas Malikussaleh, Indonesia

        **Catatan Teknis**  
        Seluruh hasil citra terenkripsi (*ciphertext*) dan *stego-image* wajib disimpan dalam format **PNG** (*lossless*) agar nilai piksel tidak berubah akibat kompresi.
        """)

# ==========================================
# 1. IMAGE ENCRYPTION (CHACHA20)
# ==========================================
elif menu == "Image Encryption (ChaCha20)":
    st.markdown('<div class="section-label">CRYPTOGRAPHY / PRIMARY MODULE</div>', unsafe_allow_html=True)
    st.title("Image Encryption — ChaCha20")
    st.markdown('<p class="muted-text">Enkripsi dan dekripsi matriks piksel citra digital menggunakan kunci 256-bit dan nonce 96-bit.</p>', unsafe_allow_html=True)

    tab_enc, tab_dec = st.tabs(["Encrypt Image", "Decrypt Image"])

    with tab_enc:
        up = st.file_uploader("Unggah Citra Asli (JPG / PNG)", type=["jpg", "jpeg", "png"], key="img_enc_up")
        if up:
            img = Image.open(up).convert("RGB")
            arr = np.array(img)
            h, w, _ = arr.shape
            st.caption(f"File: {up.name} | Dimensi: {w} x {h} piksel | Ukuran: {up.size / 1024:.1f} KB")

            col1, col2 = st.columns(2)
            with col1:
                st.image(img, caption="Original Image (Plaintext)", use_container_width=True)
                st.pyplot(plot_histogram(arr, "Histogram Citra Asli"))

            if st.button("Encrypt Image", type="primary"):
                key = get_random_bytes(32)
                nonce = get_random_bytes(12)

                t0 = time.perf_counter()
                cipher = ChaCha20.new(key=key, nonce=nonce)
                ct_bytes = cipher.encrypt(arr.tobytes())
                exec_ms = (time.perf_counter() - t0) * 1000

                ct_arr = np.frombuffer(ct_bytes, dtype=np.uint8).reshape(arr.shape)
                ct_img = Image.fromarray(ct_arr)

                with col2:
                    st.image(ct_img, caption="Encrypted Image (Ciphertext)", use_container_width=True)
                    st.pyplot(plot_histogram(ct_arr, "Histogram Ciphertext (Uniform)"))

                st.markdown('<div class="divider-line"></div>', unsafe_allow_html=True)
                st.subheader("Experimental Metrics")
                ent_orig = hitung_entropy(arr)
                ent_ct = hitung_entropy(ct_arr)
                mse, psnr = hitung_mse_psnr(arr, ct_arr)

                m1, m2, m3, m4, m5 = st.columns(5)
                m1.metric("Entropy (Original)", f"{ent_orig:.4f}")
                m2.metric("Entropy (Encrypted)", f"{ent_ct:.4f}")
                m3.metric("MSE", f"{mse:,.2f}")
                m4.metric("PSNR", f"{psnr:.2f} dB")
                m5.metric("Execution Time", f"{exec_ms:.2f} ms")

                st.subheader("Cryptographic Parameters (Simpan untuk Dekripsi)")
                st.code(f"Key (256-bit Hex)  : {key.hex()}\nNonce (96-bit Hex) : {nonce.hex()}", language="text")

                buf = io.BytesIO()
                ct_img.save(buf, format="PNG")
                st.download_button("Download Encrypted Image (.png)", buf.getvalue(), "ciphertext_chacha20.png", "image/png")

    with tab_dec:
        up_dec = st.file_uploader("Unggah Ciphertext Image (.png)", type=["png"], key="img_dec_up")
        k_hex = st.text_input("Key (Hex 64 karakter):")
        n_hex = st.text_input("Nonce (Hex 24 karakter):")

        if up_dec and k_hex and n_hex and st.button("Decrypt Image", type="primary"):
            try:
                key = bytes.fromhex(k_hex.strip())
                nonce = bytes.fromhex(n_hex.strip())
                ct_arr = np.array(Image.open(up_dec).convert("RGB"))

                t0 = time.perf_counter()
                pt_bytes = ChaCha20.new(key=key, nonce=nonce).decrypt(ct_arr.tobytes())
                exec_ms = (time.perf_counter() - t0) * 1000

                dec_img = Image.fromarray(np.frombuffer(pt_bytes, dtype=np.uint8).reshape(ct_arr.shape))
                st.success(f"Dekripsi selesai dalam {exec_ms:.2f} ms (Lossless Reconstruction).")
                st.image(dec_img, caption="Decrypted Image", width=420)

                buf = io.BytesIO()
                dec_img.save(buf, format="PNG")
                st.download_button("Download Decrypted Image (.png)", buf.getvalue(), "decrypted_chacha20.png", "image/png")
            except Exception as e:
                st.error(f"Gagal mendekripsi. Pastikan Key dan Nonce valid. Detail: {e}")

# ==========================================
# 2. TEXT ENCRYPTION (CHACHA20)
# ==========================================
elif menu == "Text Encryption (ChaCha20)":
    st.markdown('<div class="section-label">CRYPTOGRAPHY / TEXT MODULE</div>', unsafe_allow_html=True)
    st.title("Text Encryption — ChaCha20")

    tab_enc, tab_dec = st.tabs(["Encrypt Text", "Decrypt Text"])

    with tab_enc:
        plaintext = st.text_area("Plaintext Input", height=140, placeholder="Masukkan pesan teks yang akan dienkripsi...")
        encoding = st.radio("Output Encoding", ["HEX", "Base64"], horizontal=True)

        if st.button("Encrypt Text", type="primary"):
            if plaintext:
                key = get_random_bytes(32)
                nonce = get_random_bytes(12)
                t0 = time.perf_counter()
                ct = ChaCha20.new(key=key, nonce=nonce).encrypt(plaintext.encode('utf-8'))
                exec_ms = (time.perf_counter() - t0) * 1000

                ct_out = ct.hex() if encoding == "HEX" else base64.b64encode(ct).decode('utf-8')
                st.caption(f"Status: Encrypted | Encoding: {encoding} | Panjang: {len(ct_out)} karakter | Waktu: {exec_ms:.3f} ms")
                st.code(f"Ciphertext ({encoding}) : {ct_out}\nKey (Hex)          : {key.hex()}\nNonce (Hex)        : {nonce.hex()}", language="text")
            else:
                st.warning("Plaintext tidak boleh kosong.")

    with tab_dec:
        ct_in = st.text_area("Ciphertext Input", height=120)
        dec_encoding = st.radio("Input Encoding", ["HEX", "Base64"], horizontal=True, key="dec_enc_fmt")
        k_in = st.text_input("Key (Hex 64 karakter):", key="txt_k")
        n_in = st.text_input("Nonce (Hex 24 karakter):", key="txt_n")

        if st.button("Decrypt Text", type="primary"):
            try:
                ct_bytes = bytes.fromhex(ct_in.strip()) if dec_encoding == "HEX" else base64.b64decode(ct_in.strip())
                t0 = time.perf_counter()
                pt = ChaCha20.new(key=bytes.fromhex(k_in.strip()), nonce=bytes.fromhex(n_in.strip())).decrypt(ct_bytes)
                exec_ms = (time.perf_counter() - t0) * 1000
                st.success(f"Dekripsi berhasil dalam {exec_ms:.3f} ms.")
                st.text_area("Recovered Plaintext", value=pt.decode('utf-8'), height=120)
            except Exception as e:
                st.error(f"Gagal mendekripsi: {e}")

# ==========================================
# 3. INTEGRITY CHECKER (SHA-256)
# ==========================================
elif menu == "Integrity Checker (SHA-256)":
    st.markdown('<div class="section-label">CRYPTOGRAPHY / INTEGRITY</div>', unsafe_allow_html=True)
    st.title("Digital Integrity Checker — SHA-256")
    st.markdown('<p class="muted-text">SHA-256 menghasilkan sidik jari kriptografis 256-bit untuk memastikan data tidak mengalami perubahan. Catatan: SHA-256 adalah fungsi hash, bukan enkripsi.</p>', unsafe_allow_html=True)

    mode = st.radio("Sumber Data", ["Text Input", "File / Image Upload"], horizontal=True)
    if mode == "Text Input":
        txt = st.text_area("Masukkan Teks", height=120)
        if txt:
            h = hashlib.sha256(txt.encode('utf-8')).hexdigest()
            st.code(h, language="text")
    else:
        f = st.file_uploader("Unggah Berkas (Gambar, Dokumen, Audio, dll.)")
        if f:
            h = hashlib.sha256(f.getvalue()).hexdigest()
            st.caption(f"File: {f.name} ({f.size / 1024:.1f} KB)")
            st.code(h, language="text")

    st.markdown('<div class="divider-line"></div>', unsafe_allow_html=True)
    st.subheader("Hash Comparison")
    c1, c2 = st.columns(2)
    h1 = c1.text_input("Hash Nilai A:")
    h2 = c2.text_input("Hash Nilai B:")
    if h1 and h2:
        if h1.strip().lower() == h2.strip().lower():
            st.success("MATCH: Kedua nilai hash identik. Integritas data terverifikasi.")
        else:
            st.error("MISMATCH: Nilai hash berbeda. Data telah dimodifikasi atau rusak.")

# ==========================================
# 4. IMAGE STEGANOGRAPHY (LSB)
# ==========================================
elif menu == "Image Steganography (LSB)":
    st.markdown('<div class="section-label">STEGANOGRAPHY / IMAGE</div>', unsafe_allow_html=True)
    st.title("Image Steganography — Least Significant Bit")

    tab_enc, tab_dec = st.tabs(["Encode Message", "Decode Message"])

    with tab_enc:
        f = st.file_uploader("Unggah Cover Image (PNG / JPG)", type=["png", "jpg", "jpeg"], key="lsb_img_e")
        if f:
            img = Image.open(f).convert("RGB")
            arr = np.array(img)
            h, w, _ = arr.shape
            kapasitas = (arr.size // 8) - len(DELIMITER)
            st.caption(f"Dimensi: {w} x {h} piksel | Kapasitas Maksimal: {kapasitas:,} karakter")

            msg = st.text_area("Pesan Rahasia", height=120, key="lsb_msg")
            if st.button("Embed Message", type="primary"):
                if msg:
                    try:
                        t0 = time.perf_counter()
                        stego_arr = sisipkan_lsb_gambar(arr, msg)
                        exec_ms = (time.perf_counter() - t0) * 1000
                        stego_img = Image.fromarray(stego_arr)
                        mse, psnr = hitung_mse_psnr(arr, stego_arr)

                        m1, m2, m3, m4 = st.columns(4)
                        m1.metric("PSNR", f"{psnr:.2f} dB")
                        m2.metric("MSE", f"{mse:.6f}")
                        m3.metric("Payload Size", f"{len(msg)} chars")
                        m4.metric("Processing Time", f"{exec_ms:.2f} ms")

                        c1, c2 = st.columns(2)
                        c1.image(img, caption="Original Cover Image", use_container_width=True)
                        c2.image(stego_img, caption="Stego Image (Output)", use_container_width=True)

                        buf = io.BytesIO()
                        stego_img.save(buf, format="PNG")
                        st.download_button("Download Stego Image (.png)", buf.getvalue(), "stego_lsb.png", "image/png")
                    except ValueError as e:
                        st.error(str(e))
                else:
                    st.warning("Masukkan pesan rahasia terlebih dahulu.")

    with tab_dec:
        f_dec = st.file_uploader("Unggah Stego Image (.png)", type=["png"], key="lsb_img_d")
        if f_dec:
            stego_img = Image.open(f_dec).convert("RGB")
            st.image(stego_img, width=320)
            if st.button("Extract Message", type="primary"):
                res = ekstrak_lsb_gambar(np.array(stego_img))
                if res is not None:
                    st.success("Pesan tersembunyi berhasil diekstrak.")
                    st.text_area("Extracted Message", value=res, height=120)
                else:
                    st.error("Tidak ditemukan pesan rahasia pada gambar ini.")

# ==========================================
# 5. AUDIO STEGANOGRAPHY (WAV)
# ==========================================
elif menu == "Audio Steganography (WAV)":
    st.markdown('<div class="section-label">STEGANOGRAPHY / AUDIO</div>', unsafe_allow_html=True)
    st.title("Audio Steganography — LSB WAV")

    tab_enc, tab_dec = st.tabs(["Encode Audio", "Decode Audio"])

    with tab_enc:
        af = st.file_uploader("Unggah File Audio (.wav)", type=["wav"], key="wav_e")
        if af:
            audio_bytes = af.getvalue()
            with wave.open(io.BytesIO(audio_bytes), 'rb') as wv:
                sr = wv.getframerate()
                dur = wv.getnframes() / float(sr)
                cap = (wv.getnframes() * wv.getsampwidth() * wv.getnchannels() // 8) - len(DELIMITER)
            st.caption(f"File: {af.name} | Sample Rate: {sr} Hz | Durasi: {dur:.2f} detik | Kapasitas: {cap:,} karakter")
            st.audio(audio_bytes, format="audio/wav")

            msg = st.text_area("Pesan Rahasia", height=100, key="wav_msg")
            if st.button("Embed into WAV", type="primary"):
                if msg:
                    try:
                        t0 = time.perf_counter()
                        stego_audio = sisipkan_lsb_audio(audio_bytes, msg)
                        exec_ms = (time.perf_counter() - t0) * 1000
                        st.success(f"Pesan berhasil disisipkan dalam {exec_ms:.2f} ms.")
                        st.audio(stego_audio, format="audio/wav")
                        st.download_button("Download Stego Audio (.wav)", stego_audio, "stego_audio.wav", "audio/wav")
                    except Exception as e:
                        st.error(f"Gagal memproses audio: {e}")
                else:
                    st.warning("Pesan tidak boleh kosong.")

    with tab_dec:
        af_dec = st.file_uploader("Unggah Stego Audio (.wav)", type=["wav"], key="wav_d")
        if af_dec:
            st.audio(af_dec.getvalue(), format="audio/wav")
            if st.button("Extract from WAV", type="primary"):
                try:
                    res = ekstrak_lsb_audio(af_dec.getvalue())
                    if res is not None:
                        st.success("Pesan tersembunyi ditemukan.")
                        st.text_area("Extracted Message", value=res, height=120)
                    else:
                        st.error("Tidak ditemukan pesan rahasia pada berkas audio ini.")
                except Exception as e:
                    st.error(f"Error: {e}")

# ==========================================
# 6. HYBRID SECURITY (CHACHA20 + LSB)
# ==========================================
elif menu == "Hybrid Security (ChaCha20 + LSB)":
    st.markdown('<div class="section-label">HYBRID SECURITY / TWO-STAGE PIPELINE</div>', unsafe_allow_html=True)
    st.title("Hybrid Security — ChaCha20 + LSB")
    st.code("Encode : Plaintext -> ChaCha20 Encryption -> Ciphertext -> LSB Embedding -> Stego Image\nDecode : Stego Image -> LSB Extraction -> Ciphertext -> ChaCha20 Decryption -> Plaintext", language="text")

    tab_enc, tab_dec = st.tabs(["Stage 01 & 02: Encrypt & Embed", "Stage 03: Extract & Decrypt"])

    with tab_enc:
        f = st.file_uploader("Unggah Cover Image (PNG / JPG)", type=["png", "jpg", "jpeg"], key="hyb_e")
        msg = st.text_area("Pesan Rahasia (Plaintext)", height=110, key="hyb_msg")

        if f and st.button("Run Hybrid Pipeline", type="primary"):
            if msg:
                try:
                    img = Image.open(f).convert("RGB")
                    arr = np.array(img)
                    key, nonce = get_random_bytes(32), get_random_bytes(12)

                    t0 = time.perf_counter()
                    ct_hex = ChaCha20.new(key=key, nonce=nonce).encrypt(msg.encode('utf-8')).hex()
                    t_enc = (time.perf_counter() - t0) * 1000

                    t1 = time.perf_counter()
                    stego_arr = sisipkan_lsb_gambar(arr, ct_hex)
                    t_emb = (time.perf_counter() - t1) * 1000

                    stego_img = Image.fromarray(stego_arr)
                    mse, psnr = hitung_mse_psnr(arr, stego_arr)

                    m1, m2, m3, m4 = st.columns(4)
                    m1.metric("Encrypt Time", f"{t_enc:.3f} ms")
                    m2.metric("Embed Time", f"{t_emb:.2f} ms")
                    m3.metric("PSNR", f"{psnr:.2f} dB")
                    m4.metric("Ciphertext Length", f"{len(ct_hex)} chars")

                    st.subheader("Parameters (Simpan untuk Dekripsi)")
                    st.code(f"Key (Hex)   : {key.hex()}\nNonce (Hex) : {nonce.hex()}\nCiphertext  : {ct_hex}", language="text")

                    buf = io.BytesIO()
                    stego_img.save(buf, format="PNG")
                    st.download_button("Download Hybrid Stego Image (.png)", buf.getvalue(), "hybrid_stego.png", "image/png")
                except ValueError as e:
                    st.error(str(e))
            else:
                st.warning("Pesan tidak boleh kosong.")

    with tab_dec:
        f_dec = st.file_uploader("Unggah Hybrid Stego Image (.png)", type=["png"], key="hyb_d")
        k_in = st.text_input("Key (Hex 64 karakter):", key="hyb_k")
        n_in = st.text_input("Nonce (Hex 24 karakter):", key="hyb_n")

        if f_dec and k_in and n_in and st.button("Extract & Decrypt", type="primary"):
            try:
                ct_hex = ekstrak_lsb_gambar(np.array(Image.open(f_dec).convert("RGB")))
                if ct_hex is None:
                    st.error("Tidak ditemukan ciphertext tersembunyi pada gambar ini.")
                else:
                    pt = ChaCha20.new(key=bytes.fromhex(k_in.strip()), nonce=bytes.fromhex(n_in.strip())).decrypt(bytes.fromhex(ct_hex))
                    st.success("Ekstraksi dan dekripsi berhasil.")
                    st.text_area("Recovered Plaintext", value=pt.decode('utf-8'), height=120)
            except Exception as e:
                st.error(f"Gagal mendekripsi. Pastikan Key dan Nonce sesuai. Detail: {e}")
