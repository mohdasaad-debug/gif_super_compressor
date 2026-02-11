import streamlit as st
from PIL import Image, ImageSequence
import io

def get_size_format(b, factor=1024, suffix="B"):
    for unit in ["", "K", "M", "G", "T", "P"]:
        if b < factor:
            return f"{b:.2f}{unit}{suffix}"
        b /= factor
    return f"{b:.2f}Y{suffix}"

def safe_gif_save(frames, buffer, duration, loop):
    """Saves frames as a GIF with proper palette handling."""
    if not frames:
        return
    
    # Ensure frames are in Palette mode for saving
    optimized_frames = []
    for f in frames:
        # Convert to RGBA to handle transparency, then back to P
        if f.mode != "P":
            f = f.convert("RGBA").convert("P", palette=Image.ADAPTIVE, colors=255)
        optimized_frames.append(f)

    optimized_frames[0].save(
        buffer,
        format="GIF",
        save_all=True,
        append_images=optimized_frames[1:],
        optimize=True,
        duration=duration,
        loop=loop,
        disposal=2 # Essential to prevent 'ghosting' artifacts
    )

def compress_gif(uploaded_file, target_size_bytes=1024 * 1024):
    original_bytes = uploaded_file.getvalue()
    current_size = len(original_bytes)

    if current_size <= target_size_bytes:
        return original_bytes, current_size, "Already under 1 MB."

    uploaded_file.seek(0)
    img = Image.open(uploaded_file)
    
    # Metadata
    duration = img.info.get("duration", 100)
    loop = img.info.get("loop", 0)
    
    # 1. LOAD FRAMES (Memory Safety)
    # We convert to RGBA immediately to prevent 'Bad Palette' crashes during resize
    frames = [frame.copy().convert("RGBA") for frame in ImageSequence.Iterator(img)]
    
    if not frames:
        return original_bytes, current_size, "Invalid GIF."

    # Strategy 1: Resize (Most effective for size reduction)
    for scale in [0.7, 0.5, 0.3]:
        new_width = int(frames[0].width * scale)
        new_height = int(frames[0].height * scale)
        
        resized_frames = [f.resize((new_width, new_height), Image.Resampling.LANCZOS) for f in frames]
        
        output = io.BytesIO()
        safe_gif_save(resized_frames, output, duration, loop)
        compressed = output.getvalue()
        
        if len(compressed) < target_size_bytes:
            return compressed, len(compressed), f"Resized to {new_width}px"

    # Strategy 2: Frame Skipping + More Aggressive Resize
    step = 2
    new_width = int(frames[0].width * 0.25)
    new_height = int(frames[0].height * 0.25)
    
    final_frames = [f.resize((new_width, new_height), Image.Resampling.LANCZOS) for f in frames[::step]]
    
    output = io.BytesIO()
    safe_gif_save(final_frames, output, duration * step, loop)
    compressed = output.getvalue()
    
    return compressed, len(compressed), "Aggressive compression (Skip + Resize)"

# -----------------------
# Streamlit UI
# -----------------------
st.set_page_config(page_title="GIF Compressor", page_icon="📉")
st.title("📉 GIF Compressor")

uploaded_file = st.file_uploader("Upload a GIF", type=["gif"])

if uploaded_file:
    st.info(f"Original size: **{get_size_format(uploaded_file.size)}**")

    if st.button("Compress GIF"):
        with st.spinner("Processing... (Large GIFs may take a moment)"):
            try:
                data, size, method = compress_gif(uploaded_file)
                
                st.success("Done!")
                st.write(f"**Method:** {method}")

                c1, c2 = st.columns(2)
                c1.metric("Before", get_size_format(uploaded_file.size))
                c2.metric("After", get_size_format(size))

                st.download_button(
                    "Download compressed GIF",
                    data=data,
                    file_name="compressed.gif",
                    mime="image/gif",
                )
            except Exception as e:
                st.error(f"Compression failed: {e}")
                st.info("The GIF might be too large for the server's memory.")
