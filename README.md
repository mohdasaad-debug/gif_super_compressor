# GIF Compressor Tool

A simple Streamlit application to compress GIF files to under 1 MB.

## Features
- **Automatic Compression**: Tries multiple strategies to get your GLF under 1MB.
- **Strategies**:
    1.  **Optimization**: Uses PIL's built-in optimization.
    2.  **Resizing**: Iteratively reduces dimensions.
    3.  **Frame Skipping**: Reduces frame rate if necessary.

## Installation

1.  Ensure you have Python installed.
2.  Install the required packages:

```bash
pip install streamlit Pillow
```

## Usage

Run the app with:

```bash
streamlit run gif_compressor.py
```

3.  Open the URL shown in the terminal (usually `http://localhost:8501`).
