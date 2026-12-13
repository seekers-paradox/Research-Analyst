#!/usr/bin/env bash
# One-time setup for Video Studio. Safe to run again.
set -e
cd "$(dirname "$0")"
echo "1/3 Python packages"
pip install -q numpy pillow scipy soundfile kokoro-onnx
command -v ffmpeg >/dev/null || { echo "Please install ffmpeg (e.g. 'sudo apt install ffmpeg' or 'brew install ffmpeg')"; exit 1; }
mkdir -p vendor
echo "2/3 Licensed music + sound library (Kevin MacLeod CC BY 4.0, Kenney CC0 ...)"
if [ ! -d vendor/stickman-video-director ]; then
  git clone --depth 1 --filter=blob:none --sparse https://github.com/kaomei/stickman-video-director vendor/stickman-video-director
  (cd vendor/stickman-video-director && git sparse-checkout set skills/directing-stickman-videos/assets/b-audio-library)
fi
echo "3/3 Kokoro TTS voice model (~340 MB, Apache 2.0)"
mkdir -p vendor/kokoro
B=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
[ -f vendor/kokoro/kokoro-v1.0.onnx ] || curl -L -o vendor/kokoro/kokoro-v1.0.onnx $B/kokoro-v1.0.onnx
[ -f vendor/kokoro/voices-v1.0.bin ] || curl -L -o vendor/kokoro/voices-v1.0.bin $B/voices-v1.0.bin
echo "Done. Try:  python studio.py music"
