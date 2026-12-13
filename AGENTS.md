# Project Context: 《world.execute(me);》 Particle Anime MV

## 1. Tech Stack & Runtime Environment
- **OS & Encoding**: Windows 10/11. Always enforce `encoding="utf-8"` when reading/writing files or handling paths (the audio path contains Chinese characters).
- **Language & Core Libraries**: Python 3.x + `moderngl` (OpenGL 3.3+ core profile), `numpy`, `Pillow` (for crisp CJK subtitle texture generation), `pygame` or `glfw` (window context, audio sync, and keyboard playback controls).
- **Audio Source**: `world.execute(me);-Mili.mp3` (configure exact local path in the main config/constants block).
- **Target Output**: High-resolution **1920x1080 @ 60fps** (support both real-time interactive preview and offscreen FBO video export).

## 2. Visual Aesthetic & Particle Physics Rules
- **Art Style**: High-contrast **monochrome (black-and-white) virtual campus** aesthetic with crisp vector-like lines and selective RGB/red accents during glitch events.
- **Background Crispness**: Mathematical formulas, ML equations, and neural network topologies in the background must remain sharp and legible at native resolution; never blur them via low-res framebuffers.
- **Transition Rule (Strict)**: All character and scene transitions MUST use **particle dissolve and bold particle recomposition**. Do NOT use flat 2D sprite translation or chest-hole transitions.

## 3. Storyboard & Key Visual Elements
- **Protagonist & Staging**:
  - Training AI heroine acting as "God" within a virtual campus, chessboard, and scrolling code environment.
  - Expressive upper-body poses, **particle cat ears**, **F / M icons**, and a **prayer pose**.
  - Chessboard & God's hand framing sequences.
- **Narrative & Lyric-Synced Events**:
  - `"you have left"`: Trigger structural deletion/shattering of the neural network nodes and edges (avoid cluttering the frame with literal `"you"` text).
  - `"I studied..."`: Construct and illuminate the `"love"` neural network topology.
- **The 12 `"execution"` Glitch Escalation**:
  - Every vocal `"execution"` hit triggers a progressive GLSL post-processing glitch pulse.
  - **Peak at the 12th `"execution"`**: Maximum visual distortion combining heavy **red channel shift (chromatic aberration)**, **camera shake + directional motion blur**, and **spreading mosaic pixelation**.

## 4. Subtitles & Interactive Playback Controls
- **Chinese Subtitles**: Render Chinese lyrics in the **bottom-right corner** using a Windows system CJK font (e.g., `C:/Windows/Fonts/msyh.ttc` or `simhei.ttf`) rasterized via Pillow into clean RGBA textures.
- **Playback Controls**: In interactive window mode, preserve `Space` (pause/resume), `Left/Right` arrows (time scrubbing), and `Esc` (clean exit).

## 5. Agent Execution & Modification Guidelines
- **Shader & Syntax Verification**: Before running a full 60fps render, verify that all GLSL vertex/fragment shaders compile cleanly and test short timestamp windows (e.g., around the 12th `"execution"`).
- **Targeted Edits**: When tuning visual parameters (particle count, curl noise strength, bloom, glitch intensity, or lyric timestamps), modify only the relevant constants or shader uniforms without altering unrelated scene timelines.
- **Dependency Hygiene**: Keep the entry script runnable directly from VS Code / terminal on Windows without requiring Linux-only tools.