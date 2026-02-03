import streamlit as st
from PIL import Image, ImageSequence
import io

def get_size_format(b, factor=1024, suffix="B"):
    """
    Scale bytes to its proper byte format
    e.g:
        1253656 => '1.20MB'
        1253656678 => '1.17GB'
    """
    for unit in ["", "K", "M", "G", "T", "P", "E", "Z"]:
        if b < factor:
            return f"{b:.2f}{unit}{suffix}"
        b /= factor
    return f"{b:.2f}Y{suffix}"

def compress_gif(uploaded_file, target_size_bytes=1024 * 1024):
    """
    Compresses a GIF to be under the target size.
    Strategies:
    1. Optimize flag
    2. Resize (reduce dimensions)
    3. Reduce frame rate (skip frames)
    """
    
    # Read the original file to bytes
    original_bytes = uploaded_file.getvalue()
    current_size = len(original_bytes)
    
    if current_size <= target_size_bytes:
        return original_bytes, current_size, "Original size is already under 1MB."

    img = Image.open(uploaded_file)
    
    # Collect all frames
    frames = [frame.copy() for frame in ImageSequence.Iterator(img)]
    duration = img.info.get('duration', 100)
    loop = img.info.get('loop', 0)
    
    # Strategy 1: Just save with optimize=True
    output_buffer = io.BytesIO()
    frames[0].save(
        output_buffer,
        format='GIF',
        save_all=True,
        append_images=frames[1:],
        optimize=True,
        duration=duration,
        loop=loop
    )
    compressed_bytes = output_buffer.getvalue()
    if len(compressed_bytes) < target_size_bytes:
        return compressed_bytes, len(compressed_bytes), "Compressed using standard optimization."

    # Strategy 2: Resize iteratively
    # We will try scaling down by 10% each step until we hit the target or get too small
    scale_factor = 0.9
    min_width = 100 # Don't go smaller than this
    
    while scale_factor > 0.1:
        new_width = int(frames[0].width * scale_factor)
        new_height = int(frames[0].height * scale_factor)
        
        if new_width < min_width:
            break
            
        resized_frames = []
        for frame in frames:
            resized_frame = frame.resize((new_width, new_height), Image.Resampling.LANCZOS)
            resized_frames.append(resized_frame)
            
        output_buffer = io.BytesIO()
        resized_frames[0].save(
            output_buffer,
            format='GIF',
            save_all=True,
            append_images=resized_frames[1:],
            optimize=True,
            duration=duration,
            loop=loop
        )
        
        compressed_bytes = output_buffer.getvalue()
        if len(compressed_bytes) < target_size_bytes:
            return compressed_bytes, len(compressed_bytes), f"Resized to {new_width}x{new_height}."
            
        scale_factor -= 0.1

    # Strategy 3: Remove frames (if resizing didn't work effectively enough or we want to try preserving size more)
    # If we are here, we might have a very long GIF. Let's try skipping frames on the resized version (or original if resize failed unreasonably).
    # Reset to original frames for frame skipping if resizing got too small, but usually used last resized_frames
    
    step = 2
    while step < 5:
        reduced_frames = frames[::step]
        output_buffer = io.BytesIO()
        reduced_frames[0].save(
            output_buffer,
            format='GIF',
            save_all=True,
            append_images=reduced_frames[1:],
            optimize=True,
            duration=duration * step, # Adjust duration to match speed
            loop=loop
        )
        compressed_bytes = output_buffer.getvalue()
        if len(compressed_bytes) < target_size_bytes:
             return compressed_bytes, len(compressed_bytes), f"Reduced frame rate (kept 1/{step} frames)."
        step += 1

    if len(compressed_bytes) > target_size_bytes:
        # Strategy 4: Super Compress (Aggressive)
        # Resize to very small, reduce colors, skip frames
        new_width = 250
        ratio = new_width / frames[0].width
        new_height = int(frames[0].height * ratio)

        super_frames = []
        # Aggressive skip: Only keep 1 of every 4 frames
        for frame in frames[::4]:
            # Resize
            s_frame = frame.resize((new_width, new_height), Image.Resampling.LANCZOS)
            # Reduce colors (quantize to 64 colors)
            s_frame = s_frame.quantize(colors=64)
            super_frames.append(s_frame)

        output_buffer = io.BytesIO()
        super_frames[0].save(
            output_buffer,
            format='GIF',
            save_all=True,
            append_images=super_frames[1:],
            optimize=True,
            duration=duration * 4,
            loop=loop
        )
        compressed_bytes = output_buffer.getvalue()
        return compressed_bytes, len(compressed_bytes), "Super Compressed (Aggressive resize + color reduction + frame skip)"

    return compressed_bytes, len(compressed_bytes), "Best effort compression (might still be slightly over if very large)."

st.set_page_config(page_title="GIF Compressor", page_icon="📉")

st.title("📉 GIF Compressor")
st.markdown("Upload a GIF to compress it under **1 MB**.")

uploaded_file = st.file_uploader("Choose a GIF file", type=["gif"])

if uploaded_file is not None:
    original_size = uploaded_file.size
    st.info(f"Original Size: **{get_size_format(original_size)}**")
    
    if st.button("Compress GIF"):
        with st.spinner("Compressing... This may take a moment."):
            compressed_data, compressed_size, message = compress_gif(uploaded_file)
            
            st.success("Compression Complete!")
            st.markdown(f"**Method Used:** {message}")
            
            col1, col2 = st.columns(2)
            with col1:
                st.metric("Original Size", get_size_format(original_size))
            with col2:
                st.metric("Compressed Size", get_size_format(compressed_size), 
                          delta=f"{((compressed_size - original_size) / original_size):.1%}")

            st.download_button(
                label="Download Compressed GIF",
                data=compressed_data,
                file_name="compressed_output.gif",
                mime="image/gif"
            )
            
            # Optional: Show preview
            # st.image(compressed_data) # Can be slow for large gifs in browser
