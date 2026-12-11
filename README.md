# Phishing Detector

Dual-engine email phishing detector powered by **FastAPI + Playwright (Chromium)** on the backend and **React + TypeScript + Vite + Tailwind CSS (served by Nginx)** on the frontend.

**Live Demo:** http://168.144.145.79:5001/

---

## Prerequisites

- **Docker & Docker Compose v2** (`docker compose`)
- **Google Gemini API Key** (`GEMINI_API_KEY`)
- *(Only for non-Docker local dev)* Python 3.11+ and Node.js 22+

---

## Local Setup

### Option 1: Docker Compose (Recommended)

1. **Clone the repository:**
   ```bash
   git clone https://github.com/saptarshi-genai-portfolio/phishing-detector.git
   cd phishing-detector
   ```

2. **Configure backend environment variables:**
   ```bash
   cp backend/.env.example backend/.env
   ```
   Open `backend/.env` and set your `GEMINI_API_KEY`.

3. *(Optional)* **Configure ports** by creating a root `.env` file (see [Port Configuration (`.env`)](#port-configuration-env)):
   ```bash
   cp .env.example .env
   ```

4. **Build and start the services:**
   ```bash
   docker compose up --build -d
   ```

5. **Open in browser:**
   - Frontend: `http://localhost:3000`
   - Backend API docs: `http://localhost:8000/docs`
   - Stop containers anytime with `docker compose down`.

### Option 2: Without Docker (Local Dev)

1. **Backend:**
   ```bash
   cd backend
   cp .env.example .env   # set GEMINI_API_KEY
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   playwright install chromium
   uvicorn app.main:app --reload --port 8000
   ```

2. **Frontend** (in a second terminal):
   ```bash
   cd frontend
   cp .env.example .env   # change VITE_API_BASE_URL to http://localhost:8000
   npm install
   npm run dev
   ```
   The Vite dev server runs at `http://localhost:5173`.

---

## Port Configuration (`.env`)

Both [docker-compose.yml](docker-compose.yml) (local) and [docker-compose-prod.yml](docker-compose-prod.yml) (production) read host port overrides from a `.env` file placed in the same directory as the Compose file.

### Local Ports (`docker-compose.yml`)

Create `.env` in the project root (`cp .env.example .env`):

```env
FRONTEND_PORT=3000
BACKEND_PORT=8000
```

Apply changes with:
```bash
docker compose up -d
```

### Production Ports (`docker-compose-prod.yml`)

Create `/opt/phishing-detector/.env` on the production server:

```env
PROD_FRONTEND_PORT=5001
PROD_BACKEND_PORT=5002
```

Apply changes with:
```bash
docker compose -f docker-compose-prod.yml up -d
```

### Non-Docker Local Dev

Pass `--port <PORT>` to `uvicorn` and `npm run dev -- --port <PORT>`. If you change the backend port, update `VITE_API_BASE_URL` in `frontend/.env` to match.

---

## Development (Applying Changes with Docker)

Because [backend/Dockerfile](backend/Dockerfile) and [frontend/Dockerfile](frontend/Dockerfile) copy source files into the images at build time, rebuild the affected service after editing code:

- **Backend changes only (`backend/`):**
  ```bash
  docker compose up --build -d backend
  ```
- **Frontend changes only (`frontend/` or `frontend/nginx.conf`):**
  ```bash
  docker compose up --build -d frontend
  ```
- **Changes to both services:**
  ```bash
  docker compose up --build -d
  ```
- **Environment changes only (`.env` or `backend/.env`):**
  ```bash
  docker compose up -d
  ```
- **View logs / stop containers:**
  ```bash
  docker compose logs -f
  docker compose down
  ```

---

## Production Deployment (GHCR + GitHub Actions + VPS)

The repository and its pre-built **GitHub Container Registry (GHCR)** images are **public**:
- **Repository:** https://github.com/saptarshi-genai-portfolio/phishing-detector
- **GHCR Packages:** https://github.com/orgs/saptarshi-genai-portfolio/packages?repo_name=phishing-detector
- **Backend Image:** [phishing-detector/backend](https://github.com/saptarshi-genai-portfolio/phishing-detector/pkgs/container/phishing-detector%2Fbackend) (`ghcr.io/saptarshi-genai-portfolio/phishing-detector/backend:latest`)
- **Frontend Image:** [phishing-detector/frontend](https://github.com/saptarshi-genai-portfolio/phishing-detector/pkgs/container/phishing-detector%2Ffrontend) (`ghcr.io/saptarshi-genai-portfolio/phishing-detector/frontend:latest`)

Choose either deployment method below:

### Option 1: Automated CI/CD (Fork & Deploy with GitHub Actions)

Use [.github/workflows/deploy.yml](.github/workflows/deploy.yml) to automatically run tests, build and push GHCR images for your fork, and deploy to your VPS.

1. **Fork the repository:** https://github.com/saptarshi-genai-portfolio/phishing-detector
2. **Add GitHub Repository Secrets** (**Settings → Secrets and variables → Actions**):
   - `VPS_HOST` — Public IP or domain of your VPS
   - `VPS_USER` — SSH username with Docker permissions
   - `VPS_SSH_KEY` — Private SSH key matching `~/.ssh/authorized_keys` on the VPS
   - `VPS_SSH_PASSPHRASE` — SSH key passphrase (if any)
3. **Prepare the VPS** (one-time setup):
   ```bash
   sudo mkdir -p /opt/phishing-detector/backend
   sudo chown -R "$USER":"$USER" /opt/phishing-detector
   ```
   Create `/opt/phishing-detector/backend/.env` with your Gemini API key (copying settings from `backend/.env.example`):
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   GEMINI_MODEL=gemini-3.5-flash-lite
   MAX_UPLOAD_MB=10
   PLAYWRIGHT_TIMEOUT_MS=15000
   LLM_TIMEOUT_MS=30000
   LOG_LEVEL=INFO
   ```
   *(Optional)* Create `/opt/phishing-detector/.env` if you want custom `PROD_FRONTEND_PORT` / `PROD_BACKEND_PORT`.
4. **Trigger deployment:** Run the workflow manually via **Actions → Build and Deploy to VPS → Run workflow** (`workflow_dispatch`), or push a commit to `main` starting with `feat:` or `fix:`.
5. *(Optional)* In a new fork, GHCR packages default to Private. To allow unauthenticated manual pulls, change visibility to **Public** under GitHub → **Packages** → package **Settings**.

### Option 2: Manual VPS Deployment (Pull Public GHCR Images)

Because the official GHCR images are public and [docker-compose-prod.yml](docker-compose-prod.yml) defaults to them, you can deploy directly on any VPS without forking, building images, or running `docker login`.

1. **Prepare `/opt/phishing-detector` and download `docker-compose-prod.yml`:**
   ```bash
   sudo mkdir -p /opt/phishing-detector/backend
   sudo chown -R "$USER":"$USER" /opt/phishing-detector
   cd /opt/phishing-detector
   curl -fsSLO https://raw.githubusercontent.com/saptarshi-genai-portfolio/phishing-detector/main/docker-compose-prod.yml
   ```
2. **Create `/opt/phishing-detector/backend/.env`** with your `GEMINI_API_KEY` (same format as Option 1), and optionally `/opt/phishing-detector/.env` to override `PROD_FRONTEND_PORT` / `PROD_BACKEND_PORT`.
3. **Pull the public GHCR images and start the containers:**
   ```bash
   docker compose -f docker-compose-prod.yml pull
   docker compose -f docker-compose-prod.yml up -d
   ```

### Verify Production

- **Frontend UI:** `http://<VPS_HOST>:5001`
- **Proxied API Health:** `http://<VPS_HOST>:5001/api/health`
- **Direct Backend Health:** `http://<VPS_HOST>:5002/health`
