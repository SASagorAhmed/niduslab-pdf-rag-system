# NidusLab Production Deployment Guide (Vercel + cPanel NVMe)

This guide covers deploying **NidusLab** in production without Docker:

- **Frontend:** Vercel (`frontend/`, React + Vite + PDF.js)
- **Backend:** cPanel Python Application (Phusion Passenger WSGI → FastAPI via `backend/passenger_wsgi.py`)
- **Database:** cPanel MySQL (`hpcalumn_niduslabai`, InnoDB, `utf8mb4`, 5 tables)
- **Vector Store & Corpus:** Persistent NVMe storage (`chroma_db/`, `data/`, `extracted/`, `embeddings/`, `versions/`, `.models/`)
- **LLM Provider:** Google Gemini API (`GEMINI_API_KEY` server-side only)

> **Preservation rule:** Never regenerate embeddings, rebuild ChromaDB, or import old Aiven database records during deployment. Upload the existing verified assets byte-for-byte.

---

## 1. Persistent NVMe Storage Preparation (cPanel)

Store the verified corpus, ChromaDB index, original PDF, figure renders, and pinned local models **outside** your Git deployment directory so future code updates never overwrite or delete them.

Recommended persistent directory on cPanel NVMe:

```text
/home/hpcalumn/niduslab_storage/
├── data/
│   ├── Machine_Learning_Essentials.pdf       # Original 48-page PDF (SHA-256 verified)
│   └── figure_annotations.json               # Verified visual descriptions for 18 figures
├── chroma_db/                                # Existing persistent ChromaDB (177 vectors, ~2.94 MB)
├── embeddings/                               # Verified 384-dim vectors & references (~0.32 MB)
├── versions/
│   └── transcription-v2/
│       └── chunked/                          # 162 complete parents + 177 segments (~5.28 MB)
├── extracted/                                # Page renders for original figure crops (~14.90 MB)
└── .models/                                  # Pinned offline MiniLM + Cross-Encoder (~174.89 MB)
    ├── all-MiniLM-L6-v2/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/
    └── ms-marco-MiniLM-L6-v2/233902d25c440f23af6f7d6e94d2946bac0bee0a/
```

Total storage footprint: **~200 MB**. Also create a writable temporary directory for per-worker Chroma runtime copies and logs:

```bash
mkdir -p /home/hpcalumn/niduslab_storage /home/hpcalumn/tmp /home/hpcalumn/logs
chmod 750 /home/hpcalumn/niduslab_storage /home/hpcalumn/tmp /home/hpcalumn/logs
```

> Because `backend/app/main.py` copies the 2.94 MB `chroma_db/` into `NIDUS_TEMP_DIR` per Passenger worker on startup, the canonical ChromaDB files in `/home/hpcalumn/niduslab_storage/chroma_db/` remain untouched and safe from SQLite WAL lock conflicts.

---

## 2. cPanel MySQL Database Verification

The clean empty schema is already defined in `backend/database/schema.sql` (mirroring `backend/migrations/001_chat_history.sql`).

Required tables (5 total, `InnoDB`, `utf8mb4`):
1. `anonymous_users`
2. `conversations`
3. `messages`
4. `message_sources`
5. `message_figures`

Verify or apply on cPanel (Terminal or phpMyAdmin → SQL on `hpcalumn_niduslabai`):

```bash
mysql -u hpcalumn_niduslabaiuser -p hpcalumn_niduslabai < /home/hpcalumn/niduslab-backend/database/schema.sql
```

Or run the idempotent Python migration after activating the cPanel virtualenv:

```bash
cd /home/hpcalumn/niduslab-backend
python -B -m app.history_db
```

Verify active tables:

```sql
SELECT DATABASE();
SHOW TABLES;
```

Expected: `hpcalumn_niduslabai` with the exact 5 tables listed above. Do **not** import any old Aiven backup.

---

## 3. cPanel Python Application Setup (Passenger WSGI)

### 3.1 Upload Backend Source

Deploy the `backend/` folder to e.g. `/home/hpcalumn/niduslab-backend` (excluding `.venv/`, `.env`, `__pycache__/`, and `.pytest_cache/`).

### 3.2 Create the Python App in cPanel

In **cPanel → Setup Python App → Create Application**:

| Setting | Value |
|---|---|
| **Python version** | `3.12` (recommended; matches local development) |
| **Application root** | `niduslab-backend` (i.e. `/home/hpcalumn/niduslab-backend`) |
| **Application URL** | Dedicated HTTPS subdomain recommended: `https://api.yourdomain.com` (URI `/`) |
| **Application startup file** | `wsgi_app.py` *(prevents cPanel from overwriting our entrypoint on Save/Restart)* |
| **Application Entry point** | `application` |
| **Passenger log file** | `/home/hpcalumn/logs/passenger.log` |

> **Why `wsgi_app.py`?** cPanel CloudLinux Python Selector automatically owns and rewrites `passenger_wsgi.py` whenever you Save/Start/Restart in cPanel UI. Setting `wsgi_app.py` as the startup file makes cPanel's `passenger_wsgi.py` delegate cleanly to `wsgi_app.application` so cPanel never overwrites our FastAPI Passenger bridge. `wsgi_app.py` also caps native thread pools (`OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `TOKIO_WORKER_THREADS`, `RAYON_NUM_THREADS`, `anyio` workers) for CloudLinux LVE `NPROC` safety and manages FastAPI's full ASGI `lifespan` startup/shutdown cleanly.

### 3.3 Install Python Dependencies (CPU-Only PyTorch Recommended)

Enter the cPanel Python App virtual environment (copy the `source .../bin/activate` command shown at the top of cPanel's Python App page):

```bash
source /home/hpcalumn/virtualenv/niduslab-backend/3.12/bin/activate
cd /home/hpcalumn/niduslab-backend

# 1. Install CPU-only PyTorch FIRST to avoid ~2.5 GB of unused CUDA packages on shared NVMe hosting:
pip install --no-cache-dir torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu

# 2. Install remaining verified dependencies:
pip install --no-cache-dir -r requirements.txt
```

> If PyTorch `2.15.0` CPU wheel is unavailable for your cPanel Linux glibc/Python build, install the latest CPU wheel from `https://download.pytorch.org/whl/cpu` first, then install the remaining packages from `requirements.txt`.

### 3.4 Configure Backend Environment Variables

Create `/home/hpcalumn/niduslab-backend/.env` (`chmod 600 .env`) or set these in **cPanel → Setup Python App → Environment variables** (process env overrides `.env`):

| Variable | Production Value | Required |
|---|---|---|
| `GEMINI_API_KEY` | `<your live Gemini API key>` | Yes |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Recommended |
| `DB_HOST` | `localhost` | Yes (on cPanel) |
| `DB_PORT` | `3306` | Yes |
| `DB_NAME` | `hpcalumn_niduslabai` | Yes |
| `DB_USER` | `hpcalumn_niduslabaiuser` | Yes |
| `DB_PASSWORD` | `<your cPanel MySQL user password>` | Yes |
| `CORS_ALLOWED_ORIGINS` | `https://YOUR_VERCEL_APP.vercel.app` (exact origin, no trailing `/`, never `*`) | Yes |
| `COOKIE_SAMESITE` | `none` (for cross-domain Vercel ↔ cPanel HTTPS; use `strict` if same root domain / proxied) | Yes |
| `NIDUS_DATA_ROOT` | `/home/hpcalumn/niduslab_storage` | Yes (recommended) |
| `NIDUS_TEMP_DIR` | `/home/hpcalumn/tmp` | Recommended |
| `NIDUS_TRUST_PROXY` | `1` | Recommended |
| `NIDUS_RATE_LIMIT_PER_MINUTE` | `60` | Recommended |
| `NIDUS_ASK_RATE_LIMIT_PER_MINUTE` | `20` | Recommended |
| `NIDUS_CROSS_ENCODER` | `1` | Recommended |
| `NIDUS_LOG_LEVEL` | `INFO` | Optional |
| `NIDUS_LOG_FILE` | `/home/hpcalumn/logs/niduslab_api.log` | Optional |
| `NIDUS_PASSENGER_TIMEOUT` | `120` | Optional |

### 3.5 Enable HTTPS & Restart Passenger

1. Ensure AutoSSL / Let's Encrypt HTTPS is active on `https://api.yourdomain.com`.
2. In cPanel → Setup Python App, click **Restart** (or run `touch /home/hpcalumn/niduslab-backend/tmp/restart.txt`).
3. Verify the backend directly:
   ```bash
   curl -i https://api.yourdomain.com/health
   # Expected: HTTP/2 200  {"status":"ok"}

   curl -I https://api.yourdomain.com/reference/Machine_Learning_Essentials.pdf
   # Expected: HTTP/2 200  Content-Type: application/pdf
   ```

---

## 4. Vercel Frontend Setup (`frontend/`)

### 4.1 Import Repository in Vercel

1. Go to **Vercel → Add New → Project** and select your GitHub repository.
2. Configure **Build & Development Settings**:
   - **Root Directory:** `frontend` *(critical — `frontend/vercel.json` and `frontend/package.json` live here)*
   - **Framework Preset:** `Vite`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
   - **Install Command:** `npm ci`
3. Add **Environment Variable** (for Production & Preview):

| Variable | Value |
|---|---|
| `VITE_API_BASE_URL` | `https://api.yourdomain.com` *(no trailing slash)* |

4. Deploy! Note the final HTTPS production URL (e.g. `https://niduslab.vercel.app` or your custom domain `https://niduslab.yourdomain.com`).
5. Update `CORS_ALLOWED_ORIGINS` on cPanel to match the **exact** Vercel HTTPS origin(s) (comma-separated if you use both a custom domain and `*.vercel.app`), then restart the cPanel Python App.

### 4.2 First-Party Cookie Best Practice (Safari / Chrome Privacy)

Anonymous chat history uses the `__Host-nidus-device` HTTP-only secure cookie (`Secure; HttpOnly; Path=/`).

- **Best reliability across all browsers (including Safari ITP):** Map both frontend and backend under your own root domain — e.g. `https://app.yourdomain.com` on Vercel and `https://api.yourdomain.com` on cPanel. Because both share the same site (`yourdomain.com`), cookies remain first-party (`same-site`).
- **Cross-domain (`*.vercel.app` ↔ `api.yourdomain.com`):** Supported out of the box when `COOKIE_SAMESITE=none` and `CORS_ALLOWED_ORIGINS=https://your-app.vercel.app` are set over HTTPS. If a browser blocks third-party cookies, the frontend gracefully falls back to browser-local storage while preserving full RAG Q&A, PDF viewer, figures, and tables.

---

## 5. Deployment Sequence

1. **Database:** Confirm `hpcalumn_niduslabai` has all 5 empty tables (`SHOW TABLES`).
2. **NVMe Storage:** Upload `data/`, `chroma_db/`, `extracted/`, `embeddings/`, `versions/`, and `.models/` to `/home/hpcalumn/niduslab_storage/` and verify SHA-256 of `Machine_Learning_Essentials.pdf`.
3. **Backend on cPanel:** Upload `backend/`, create the Python App pointing to `passenger_wsgi.py` → `application`, install CPU PyTorch + `requirements.txt`, configure `.env` / cPanel env vars with `DB_HOST=localhost`, enable HTTPS, and restart Passenger.
4. **Backend Smoke Checks:** Verify `/health`, `/reference/Machine_Learning_Essentials.pdf`, `/ui/book-visual`, and `POST /ask` on the live HTTPS backend URL.
5. **Frontend on Vercel:** Import repo with Root Directory `frontend`, set `VITE_API_BASE_URL=https://api.yourdomain.com`, deploy, and capture the live Vercel URL.
6. **Finalize CORS:** Set exact `CORS_ALLOWED_ORIGINS=<Vercel HTTPS URL>` on cPanel, restart Passenger, and verify end-to-end in the browser.

---

## 6. Post-Deployment Hosting Verification Checklist

Perform these checks after uploading to cPanel + Vercel (cannot be verified until live hosting is provisioned):

- [ ] `GET https://api.yourdomain.com/health` returns `200 {"status":"ok"}`.
- [ ] `OPTIONS https://api.yourdomain.com/ui/history` from the live Vercel origin returns `Access-Control-Allow-Origin: <Vercel URL>` and `Access-Control-Allow-Credentials: true`.
- [ ] Open the live Vercel URL in Chrome and confirm:
  - Light & Dark themes render cleanly and persist on reload.
  - Chat history initializes with `200` on `/ui/history` (no CORS or 403 errors).
  - Asking `"House-price model: 70 m², 5 years old. Price?"` returns `$179,500`, saves to MySQL, and persists after page reload.
  - Opening the same Vercel URL in an Incognito window creates a separate anonymous user that cannot see the first window's conversations.
  - Asking `"What is the difference between ReLU and Leaky ReLU shown in Figure 8.2.1?"` displays Figure 8.2.1 and opens the PDF viewer at page 39 with exact highlight and SHA-256 verification.
  - Asking `"What is the capital of Iceland?"` returns the exact book-only abstention with zero sources.
- [ ] Check `/home/hpcalumn/logs/passenger.log` and `niduslab_api.log` to confirm no secrets, passwords, or API keys appear in logs.
