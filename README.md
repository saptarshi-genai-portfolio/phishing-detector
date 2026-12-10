# Phishing Detector

Dual-engine email phishing detector using **FastAPI + Playwright (Chromium)** on the backend and **React + TypeScript + Vite + Tailwind CSS (served by Nginx)** on the frontend.

When running in Docker Compose:
- **Frontend (`frontend`)** builds via a multi-stage Dockerfile (Node 22 → Nginx 1.27) and serves the UI on host port `3000` (configurable).
- **Backend (`backend`)** runs on `mcr.microsoft.com/playwright/python:v1.58.0-noble` with FastAPI/Uvicorn and Chromium on host port `8000` (configurable).
- **Internal networking:** Nginx proxies `/api/*` requests directly to `http://backend:8000/*` over the internal Docker Compose network, so the browser talks to a single origin without CORS issues.

---

## Prerequisites (Any PC: Linux, macOS, Windows)

1. **Git** (to clone the repository)
2. **Docker & Docker Compose v2** (`docker compose` CLI):
   - **Windows / macOS:** Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) and ensure it is running.
   - **Linux:** Install Docker Engine and the Docker Compose plugin (`docker compose version` should report v2+).
3. **Google Gemini API Key** (`GEMINI_API_KEY`) for the backend LLM configuration.

Verify Docker is ready:

```bash
docker --version
docker compose version
```

---

## Step-by-Step: Build & Serve with Docker (Local Build, No Docker Hub Required)

### Step 1: Clone the Repository

```bash
git clone <your-repo-url>
cd phishing-detector
```

### Step 2: Configure Environment Variables

Create the backend environment file from the template:

- **Linux / macOS:**
  ```bash
  cp backend/.env.example backend/.env
  ```
- **Windows (PowerShell):**
  ```powershell
  Copy-Item backend\.env.example backend\.env
  ```

Open `backend/.env` and set your Gemini API key:

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
MAX_UPLOAD_MB=10
PLAYWRIGHT_TIMEOUT_MS=15000
LLM_TIMEOUT_MS=30000
LOG_LEVEL=INFO
```

*(Optional)* If you want to change the default host ports (`3000` for frontend, `8000` for backend), create a root `.env` file from `.env.example`:

- **Linux / macOS:**
  ```bash
  cp .env.example .env
  ```
- **Windows (PowerShell):**
  ```powershell
  Copy-Item .env.example .env
  ```

Edit `.env`:
```env
FRONTEND_PORT=3000
BACKEND_PORT=8000
```

### Step 3: Build Images and Start Both Services

From the project root (`phishing-detector/`), run:

```bash
docker compose up --build -d
```

What this command does:
1. Builds the `backend` image from `backend/Dockerfile` (`mcr.microsoft.com/playwright/python:v1.58.0-noble`), installs Python packages from `backend/requirements.txt`, and runs `playwright install chromium`. *(The first build downloads the Playwright base image and may take several minutes; subsequent builds are cached.)*
2. Builds the `frontend` image from `frontend/Dockerfile` (`npm ci` → `npm run build` with `VITE_API_BASE_URL=/api` → copies `dist/` into `nginx:1.27-alpine`).
3. Starts `backend`, waits for its `/health` check to pass, then starts `frontend`.

### Step 4: Verify Frontend, Backend, Proxy, and Playwright

1. **Check container status** (both should be `Up`, and `backend` should show `healthy`):
   ```bash
   docker compose ps
   ```

2. **Check the backend through the Nginx reverse proxy:**
   ```bash
   curl http://localhost:3000/api/health
   ```
   Expected response:
   ```json
   {"status":"ok","model":"gemini-3.1-flash-lite"}
   ```

3. **Check the backend directly:**
   ```bash
   curl http://localhost:8000/health
   ```

4. **Open in your browser:**
   - **Frontend UI:** `http://localhost:3000`
   - **Backend OpenAPI Docs:** `http://localhost:8000/docs`

5. *(Optional)* **Verify Playwright Chromium inside the backend container:**
   ```bash
   docker compose exec backend python -c "from playwright.sync_api import sync_playwright; p = sync_playwright().start(); b = p.chromium.launch(); b.close(); p.stop(); print('playwright_ok')"
   ```

---

## Changing Ports Anytime

You can override `FRONTEND_PORT` and `BACKEND_PORT` without editing `docker-compose.yml`:

- **Persistent (recommended):** Set them in a root `.env` file and run:
  ```bash
  docker compose up -d
  ```
- **One-off in Linux / macOS:**
  ```bash
  FRONTEND_PORT=8080 BACKEND_PORT=8001 docker compose up -d
  ```
- **One-off in Windows (PowerShell):**
  ```powershell
  $env:FRONTEND_PORT="8080"; $env:BACKEND_PORT="8001"; docker compose up -d
  ```

---

## Updating After Code or Config Changes

Because Docker copies your code into the images at build time, run the matching command from the project root after editing files:

- **Updated both `frontend/` and `backend/` (or unsure):**
  ```bash
  docker compose up --build -d
  ```
- **Updated `backend/` code only:**
  ```bash
  docker compose up --build -d backend
  ```
- **Updated `frontend/` code (or `frontend/nginx.conf`) only:**
  ```bash
  docker compose up --build -d frontend
  ```
- **Updated only `.env`, `backend/.env`, or `FRONTEND_PORT` / `BACKEND_PORT` (no code changes):**
  ```bash
  docker compose up -d
  ```

*(Docker caches `pip install` and `npm ci` layers automatically, so code-only rebuilds take just a few seconds unless `backend/requirements.txt` or `frontend/package*.json` changed.)*

---

## Common Docker Commands

| Action | Command |
| --- | --- |
| View live logs (both services) | `docker compose logs -f` |
| View backend logs only | `docker compose logs -f backend` |
| Rebuild & restart after code edits | `docker compose up --build -d` |
| Clean rebuild (ignore cache) | `docker compose build --no-cache && docker compose up -d` |
| Stop and remove containers | `docker compose down` |
| Stop and remove local built images | `docker compose down --rmi local` |

---

## Project Structure

```text
phishing-detector/
├── docker-compose.yml        # Multi-service orchestration (backend + frontend)
├── .env.example              # Optional host port overrides (FRONTEND_PORT, BACKEND_PORT)
├── AGENTS.md                 # Project architecture and development rules
├── backend/
│   ├── Dockerfile            # Playwright Python base + FastAPI/Uvicorn
│   ├── .dockerignore
│   ├── .env.example          # Backend environment template
│   ├── requirements.txt
│   └── app/
│       ├── main.py           # FastAPI app factory
│       ├── config.py         # pydantic-settings configuration
│       ├── schemas.py        # Pydantic response models
│       └── routers/
│           └── health.py     # GET /health
└── frontend/
    ├── Dockerfile            # Multi-stage Node 22 build -> Nginx serve
    ├── nginx.conf            # Static SPA hosting + /api/ proxy to backend:8000
    ├── .dockerignore
    ├── .env.example          # VITE_API_BASE_URL template
    ├── package.json
    └── src/
```

---

## Local Development (Without Docker)

If you want to run both services directly on your host machine:

1. **Backend:**
   ```bash
   cd backend
   python -m venv .venv
   # Linux/macOS: source .venv/bin/activate
   # Windows PowerShell: .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   playwright install chromium
   uvicorn app.main:app --reload --port 8000
   ```

2. **Frontend** (in a second terminal):
   ```bash
   cd frontend
   cp .env.example .env   # change VITE_API_BASE_URL to http://localhost:8000 for non-Docker dev
   npm install
   npm run dev
   ```

---

## CI/CD & Production Deployment (GitHub Actions + GHCR + VPS)

For public repositories, **GitHub Actions** and **GitHub Container Registry (GHCR)** are free (`ubuntu-latest` minutes and public package storage/pulls).

Pushing to `main` triggers [.github/workflows/deploy.yml](.github/workflows/deploy.yml):
1. **`test`** — Runs backend `pytest` unit tests and frontend `npm run lint && npm run build`.
2. **`build-and-push`** — Builds `backend` and `frontend` images using [docker-compose-prod.yml](docker-compose-prod.yml) and pushes `:latest` and `:<short-sha>` tags to `ghcr.io/<owner>/<repo>/backend` and `ghcr.io/<owner>/<repo>/frontend`.
3. **`deploy`** — Copies `docker-compose-prod.yml` to `/opt/phishing-detector/` on your VPS, logs into GHCR, pulls the latest images, and starts both containers (`frontend` on port **`5001`**, `backend` on port **`5002`**).

### One-Time Setup

1. **GitHub Repository Secrets** (**Settings → Secrets and variables → Actions**):
   - `VPS_HOST` — Public IP or domain of your VPS
   - `VPS_USER` — SSH username (with Docker permission)
   - `VPS_SSH_KEY` — Private SSH key matching `~/.ssh/authorized_keys` on the VPS
   - `VPS_SSH_PASSPHRASE` — Passphrase for the SSH key (if any)

2. **VPS Preparation** (run once on your VPS):
   ```bash
   sudo mkdir -p /opt/phishing-detector/backend
   sudo chown -R "$USER":"$USER" /opt/phishing-detector
   cat <<'EOF' > /opt/phishing-detector/backend/.env
   GEMINI_API_KEY=your_gemini_api_key_here
   GEMINI_MODEL=gemini-3.1-flash-lite
   MAX_UPLOAD_MB=10
   PLAYWRIGHT_TIMEOUT_MS=15000
   LLM_TIMEOUT_MS=30000
   LOG_LEVEL=INFO
   EOF
   ```

3. **Optional — Make GHCR Packages Public:**
   Newly pushed GHCR packages default to Private. In GitHub → **Packages** → select each package (`backend` / `frontend`) → **Package settings** → **Change visibility** → **Public**.

4. **Verify Live Deployment:**
   - Frontend UI: `http://<VPS_HOST>:5001`
   - Proxied API Health: `http://<VPS_HOST>:5001/api/health`
   - Direct Backend Health: `http://<VPS_HOST>:5002/health`

---

## Future Note: Docker Hub Deployment

Right now, `docker-compose.yml` builds images locally from `./backend` and `./frontend`, so anyone can run the stack on any PC without pulling from Docker Hub. When you are ready to publish images later:
1. Add `image: <dockerhub-username>/phishing-detector-backend:latest` and `image: <dockerhub-username>/phishing-detector-frontend:latest` to `docker-compose.yml`.
2. Log in and push:
   ```bash
   docker login
   docker compose build
   docker compose push
   ```
3. On any target PC, run `docker compose pull && docker compose up -d`.

