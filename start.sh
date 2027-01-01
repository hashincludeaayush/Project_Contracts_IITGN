#!/usr/bin/env sh
set -eu

# Build Chroma index on cold boot only if missing and an embedding API key is configured
if [ ! -d "data/index_partial/chroma" ]; then
  if [ -n "${AZURE_FOUNDRY_API_KEY:-}" ] || [ -n "${OPENAI_API_KEY:-}" ]; then
    echo "Building data/index_partial..."
    python -m src.retrieval.index --include-partial --index-dir data/index_partial --rebuild
  else
    echo "Warning: No API key configured; skipping index build. Register Radar, Eval Lab, and Trust Gate remain active."
  fi
fi

exec streamlit run app.py \
  --server.port "${PORT:-8501}" \
  --server.address 0.0.0.0 \
  --server.headless true
