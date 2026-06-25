#!/bin/bash
set -e

echo "╔══════════════════════════════════════════╗"
echo "║  Sharing via ngrok                       ║"
echo "╚══════════════════════════════════════════╝"
echo ""

PORT=${PORT:-8000}

if ! curl -s http://localhost:$PORT/api/health > /dev/null 2>&1; then
    echo "❌ Backend not running on port $PORT."
    echo "   Start it first: make run"
    exit 1
fi
echo "✅ Backend detected"

if ! command -v ngrok &> /dev/null; then
    echo "📦 Installing ngrok..."
    brew install ngrok
    echo ""
    echo "⚠️  1. Sign up at https://ngrok.com"
    echo "   2. Run: ngrok config add-authtoken YOUR_TOKEN"
    echo "   3. Then: make share"
    exit 1
fi

echo "🚀 Creating public tunnel..."
ngrok http $PORT --log=stdout 2>&1 | while read line; do
    if echo "$line" | grep -q "url="; then
        URL=$(echo "$line" | grep -o 'https://[^ ]*')
        echo ""
        echo "╔══════════════════════════════════════════╗"
        echo "║  🔗 $URL  ║"
        echo "║                                          ║"
        echo "║  Share this link to demo the assistant   ║"
        echo "╚══════════════════════════════════════════╝"
    fi
done
