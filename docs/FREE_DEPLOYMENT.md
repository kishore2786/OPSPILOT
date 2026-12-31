# Free Cloud Deployment Guide (OPSPILOT)

Deploy the entire OPSPILOT stack for **\$0/month** using free tiers:

| Layer | Recommended Free Platform | Free Limits |
| :--- | :--- | :--- |
| **PostgreSQL Database** | **Neon** (`neon.tech`) | Free forever serverless Postgres (0.5 GB, no 30-day expiry) |
| **FastAPI Backend + WebSockets** | **Render** (`render.com`) | Free Web Service (sleeps after 15 min idle; wakes in ~30s) |
| **React / Vite Frontend** | **Vercel** (`vercel.com`) | Free Hobby plan (global CDN + HTTPS) |
| **Code Hosting & CI** | **GitHub** | Free public/private repo + GitHub Actions |

---

## Step 1 — Push OPSPILOT to GitHub

```powershell
cd C:\OPSPILOT
git remote add origin https://github.com/<YOUR_USERNAME>/OPSPILOT.git
git push -u origin main
```

---

## Step 2 — Create Free PostgreSQL Database (Neon)

1. Sign up at https://neon.tech and click **New Project** → name it `opspilot`.
2. Copy the PostgreSQL connection string (`postgresql://USER:PASS@HOST/neondb?sslmode=require`).
3. Change the prefix from `postgresql://` to **`postgresql+psycopg://`** so SQLAlchemy uses `psycopg` v3:
   ```text
   postgresql+psycopg://USER:PASS@HOST/neondb?sslmode=require
   ```

---

## Step 3 — Deploy FastAPI Backend (Render)

1. Sign in at https://render.com with GitHub.
2. Click **New + → Blueprint** and select your `OPSPILOT` repo (auto-detects `render.yaml`).
   - *Or* create a **Web Service** manually:
     - **Root Directory:** `backend`
     - **Build Command:** `pip install -r requirements.txt`
     - **Start Command:** `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
     - **Health Check Path:** `/api/v1/health`
3. Set Environment Variables:
   - `DATABASE_URL` = your Neon `postgresql+psycopg://...` URL
   - `JWT_SECRET_KEY` = auto-generated strong secret (Render generates it automatically via Blueprint)
   - `ENVIRONMENT` = `production`
   - `DEBUG` = `false`
   - `SEED_DEMO_DATA` = `false` (set to `true` temporarily ONLY if you want demo sample records, then immediately change admin password and turn off!)
   - `CORS_ORIGINS` = `https://<your-vercel-app>.vercel.app` (update after Step 4)
4. Wait for deploy → test `https://<your-render-app>.onrender.com/api/v1/health`.

---

## Step 4 — Deploy Frontend (Vercel)

1. Sign in at https://vercel.com with GitHub.
2. Click **Add New → Project** → import `OPSPILOT`.
3. Configure:
   - **Root Directory:** `desktop`
   - **Framework Preset:** `Vite` (auto-detected via `desktop/vercel.json`)
   - **Environment Variable:**
     - `VITE_API_BASE_URL` = `https://<your-render-app>.onrender.com` *(no trailing slash)*
4. Click **Deploy**.
5. Copy your live Vercel URL (`https://<your-project>.vercel.app`) and paste it into Render's `CORS_ORIGINS` environment variable, then redeploy the backend.

---

## Step 5 — Seed Your First Admin Account (Safely)

Using the Render Shell (or locally pointing `DATABASE_URL` at Neon for one command):
```powershell
$env:DATABASE_URL="postgresql+psycopg://USER:PASS@HOST/neondb?sslmode=require"
$env:DEMO_ADMIN_EMAIL="you@yourdomain.com"
$env:DEMO_ADMIN_PASSWORD="YourStrongUniquePassword!2026"
C:\OPSPILOT\backend\.venv\Scripts\python.exe C:\OPSPILOT\database\seed.py
```
Then remove `DEMO_ADMIN_PASSWORD` from your shell session.

---

## Notes on Free-Tier Limitations

- **Render Free Web Service** spins down after 15 minutes of inactivity; the first request after sleep takes ~30–50 seconds.
- **Render ephemeral disk:** Ticket file uploads stored in `./uploads` reset on redeploy on free tier. For persistent attachments in production, attach Cloudflare R2 (free 10 GB) or S3.
- **Desktop `.exe`/`.msi`:** When you build the Tauri 2 installer later, point `VITE_API_BASE_URL` to your live Render HTTPS URL and your desktop app will connect straight to the cloud!
