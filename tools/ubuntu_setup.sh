#!/usr/bin/env bash
# Ubuntu (VMware) one-shot setup for Podcast & Courtroom Shorts Factory.
# Run from the cloned repository root:
#   bash tools/ubuntu_setup.sh
set -euo pipefail

cd "$(dirname "$0")/.."
echo "=== Podcast & Courtroom Shorts Factory — Ubuntu Setup ==="

echo "[1/5] Installing system packages (ffmpeg, python3, fonts)..."
sudo apt-get update -y
sudo apt-get install -y \
  ffmpeg \
  git \
  curl \
  unzip \
  python3 \
  python3-venv \
  python3-pip \
  fonts-liberation \
  fonts-dejavu-core \
  tmux

if ! command -v deno >/dev/null 2>&1 && [ ! -x "$HOME/.deno/bin/deno" ]; then
  echo "[2/5] Installing Deno (needed by yt-dlp for YouTube)..."
  curl -fsSL https://deno.land/install.sh | sh
else
  echo "[2/5] Deno already installed."
fi

echo "[3/5] Setting up Python virtual environment..."
if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
./.venv/bin/python -m pip install --upgrade pip
./.venv/bin/python -m pip install -r requirements.txt

echo "[4/5] Making shell scripts executable and ensuring directory permissions..."
chmod +x factory.sh install.sh tools/ubuntu_setup.sh
chmod -R u+rwX output workdir assets 2>/dev/null || true

echo "[5/5] Migrating any Windows paths in factory.db / schedule_manifest.json..."
if [ -f factory.db ] || [ -f schedule_manifest.json ]; then
  ./.venv/bin/python tools/migrate_paths_linux.py || true
fi

echo ""
echo "=== Ubuntu Setup Complete ==="
echo "Next steps:"
echo "  1. Ensure .env, client_secret.json, youtube_token.json, factory.db, schedule_manifest.json, and output/ are copied into $(pwd)"
echo "  2. If you just copied factory.db/schedule_manifest.json, run: ./.venv/bin/python tools/migrate_paths_linux.py"
echo "  3. Verify YouTube & DB: ./.venv/bin/python tools/check_db_status.py && ./factory.sh auth-youtube"
echo "  4. Start 24/7 video producer + uploader in background: tmux new -d -s shorts './.venv/bin/python tools/server_loop.py'"
