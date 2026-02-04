import streamlit as st
from PIL import Image, ImageSequence
import io


def get_size_format(b, factor=1024, suffix="B"):
    for unit in ["", "K", "M", "G", "T", "P"]:
        if b < factor:
            return f"{b:.2f}{unit}{suffix}"
        b /= factor
    return f"{b:.2f}Y{suffix}"


def safe_gif_save(frames, buffer, duration, loop, optimize=True):
    """
    Save GIF safely on Streamlit Cloud.
    Falls back if optimize=True crashes.
    """
    try:
        frames[0].save(
            buffer,
            format="GIF",
            save_all=True,
            append_images=frames[1:],
            optimize=optimize,
            duration=duration,
            loop=loop,
        )
    except Exception:
        frames[0].save(
            buffer,
            format="GIF",
            save_all=True,
            append_images=frames[1:],
            optimize=False,
            duration=duration,
            loop=loop,
        )


def compress_gif(uploaded_file, target_size_bytes=1024 * 1024):
    # Read original bytes
    original_bytes = uploaded_file.getvalue()
    current_size = len(original_bytes)

    if current_size <= target_size_bytes:
        return original_bytes, current_size, "Already under 1 MB."

    # 🔑 CRITICAL FIX
    uploaded_file.seek(0)
    img = Image.open(uploaded_file)

    frames = [frame.copy() for frame in ImageSequence.Iterator(img)]

    if not frames:
        return original_bytes, current_size, "Invalid or empty GIF."

    duration = img.info.get("duration", 100)
    loop = img.info.get("loop", 0)

    # -----------------------
    # Strategy 1: Optimize
    # -----------------------
    output = io.BytesIO()
    safe_gif_save(frames, output, duration, loop, optimize=True)
    compressed = output.getvalue()

    if len(compressed) < target_size_bytes:
        return compressed, len(compressed), "Standard optimization"

    # -----------------------
    # Strategy 2: Resize
    # -----------------------
    scale = 0.9
    min_width = 100

    while scale > 0.1:
        new_width = int(frames[0].width * scale)
        new_height = int(frames[0].height * scale)

        if new_width < min_width:
            break

        resized_frames = [
            frame.resize((new_width, new_height), Image.Resampling.LANCZOS)
            for frame in frames
        ]

        output = io.BytesIO()
        safe_gif_save(resized_frames, output, duration, loop)
        compressed = output.getvalue()

        if len(compressed) < target_size_bytes:
            return (
                compressed,
                len(compressed),
                f"Resized to {new_width}×{new_height}",
            )

        scale -= 0.1

    # -----------------------
    # Strategy 3: Frame skip
    # -----------------------
    step = 2
    while step <= 4:
        reduced_frames = frames[::step]

        if len(reduced_frames) < 2:
            break

        output = io.BytesIO()
        safe_gif_save(
            reduced_frames,
            output,
            duration * step,
            loop,
        )
        compressed = output.getvalue()

        if len(compressed) < target_size_bytes:
            return (
                compressed,
                len(compressed),
                f"Frame skip (1/{step})",
            )

        step += 1

    # -----------------------
    # Strategy 4: Super compress
    # -----------------------
    new_width = min(250, frames[0].width)
    ratio = new_width / frames[0].width
    new_height = int(frames[0].height * ratio)

    super_frames = []
    for frame in frames[::4]:
        f = frame.resize((new_width, new_height), Image.Resampling.LANCZOS)
        f = f.quantize(colors=64)
        super_frames.append(f)

    output = io.BytesIO()
    safe_gif_save(
        super_frames,
        output,
        duration * 4,
        loop,
    )
    compressed = output.getvalue()

    return (
        compressed,
        len(compressed),
        "Super compressed (resize + colors + frame skip)",
    )


# -----------------------
# Streamlit UI
# -----------------------
st.set_page_config(page_title="GIF Compressor", page_icon="📉")
st.title("📉 GIF Compressor")
st.markdown("Upload a GIF and compress it under **1 MB**.")

uploaded_file = st.file_uploader("Choose a GIF file", type=["gif"])

if uploaded_file:
    st.info(f"Original size: **{get_size_format(uploaded_file.size)}**")

    if st.button("Compress GIF"):
        with st.spinner("Compressing…"):
            data, size, method = compress_gif(uploaded_file)

        st.success("Done!")
        st.markdown(f"**Method used:** {method}")

        col1, col2 = st.columns(2)
        with col1:
            st.metric("Original", get_size_format(uploaded_file.size))
        with col2:
            st.metric("Compressed", get_size_format(size))

        st.download_button(
            "Download compressed GIF",
            data=data,
            file_name="compressed.gif",
            mime="image/gif",
        )
