# Deploying CIA - Contract Intelligence Assistance (`web_app_demo`) on Render

## 1. Push this branch to GitHub
```powershell
git add app.py start.sh render.yaml requirements-render.txt .streamlit/ webapp/ assets/ RENDER_DEPLOY.md
git commit -m "Add v3 dark neumorphic/glassmorphic Streamlit app and Render config"
git push -u origin web_app_demo
```

## 2. Deploy on Render (Blueprint or Web Service)
- **Option 1 (Blueprint — recommended):** In Render Dashboard click **New + → Blueprint**, select your repo, choose branch `web_app_demo`, and Render automatically reads `render.yaml`.
- **Option 2 (Manual Web Service):**
  - **Branch:** `web_app_demo`
  - **Runtime:** Python 3 (`PYTHON_VERSION=3.11.11`)
  - **Build Command:** `pip install -r requirements-render.txt`
  - **Start Command:** `sh start.sh`
  - **Health Check Path:** `/_stcore/health`

## 3. Set Environment Variables in Render
Add the four secrets from your local `.env` under **Environment**:
- `AZURE_FOUNDRY_BASE_URL`
- `AZURE_FOUNDRY_API_KEY`
- `AZURE_FOUNDRY_SWEDEN_BASE_URL`
- `AZURE_FOUNDRY_SWEDEN_API_KEY`

*(Note: `data/index_partial/` is gitignored, so `start.sh` builds it automatically on first boot in ~15 seconds when your API key is present. To avoid rebuilding on restarts, attach a Render Persistent Disk at `/opt/render/project/src/data/index_partial` or switch `plan: free` if testing without a persistent disk.)*
