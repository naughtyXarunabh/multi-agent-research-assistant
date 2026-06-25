#!/bin/bash
set -e

echo "╔══════════════════════════════════════════╗"
echo "║  Multi-Agent Research Assistant Setup    ║"
echo "╚══════════════════════════════════════════╝"
echo ""

# Check Python
PYTHON=$(command -v python3 || command -v python)
if [ -z "$PYTHON" ]; then
    echo "❌ Python 3 not found. Install it first."
    exit 1
fi
echo "✅ Python: $($PYTHON --version)"

# Check Ollama
if command -v ollama &> /dev/null; then
    echo "✅ Ollama found"
else
    echo "⚠️  Ollama not found. Install from https://ollama.ai"
fi

# Create directories
mkdir -p data chroma_db uploads logs knowledge

# Install deps
echo ""
echo "📦 Installing Python packages..."
pip3 install -r backend/requirements.txt

# Create .env if missing
if [ ! -f .env ]; then
    cp .env.example .env
    echo "✅ Created .env from .env.example"
fi

echo ""
echo "╔══════════════════════════════════════════╗"
echo "║  Setup complete!                         ║"
echo "║                                          ║"
echo "║  Run: make run                           ║"
echo "║  Open: http://localhost:8000             ║"
echo "╚══════════════════════════════════════════╝"
