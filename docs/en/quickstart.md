# NAS Platform Quick Start (English)

Visual **Neural Architecture Search** workbench built on django-vue3-admin. Submit DARTS jobs from the browser, watch training curves and architecture evolution, then compare retrain results.

## Demo Flow

1. **Create task** — Algorithm DARTS + MNIST + preset "Quick verify (CPU)"
2. **Live curves** — Open task detail while running; metrics poll every 3s
3. **Architecture evolution** — Alpha heatmaps during search (mid-range preset recommended)
4. **Retrain & compare** — After search, retrain on test set; use **Compare** page with retrain accuracy as the main metric

Screenshots: see [../screenshots/README.md](../screenshots/README.md)

## Requirements

- Python >= 3.11 (3.9+ may work)
- Node.js >= 20
- Redis (optional; Celery async training)
- CUDA (optional; CPU works with small presets)

## Local Setup

```bash
git clone <your-repo-url>
cd <repo>

# Backend
cd backend
cp conf/env.example.py conf/env.py
pip3 install -r requirements.txt
python3 manage.py migrate
python3 manage.py init
python3 manage.py nas_seed_demo   # optional DARTS/RSPS/SNAS demo tasks with synthetic curves

# Celery (if Redis is running)
celery -A application worker -l info --pool=solo --concurrency=1

# Frontend
cd ../web
yarn install
yarn dev
```

Login: `superadmin` / `admin123456` → **NAS Platform** menu.

## Docker

```bash
cp .env.example .env
docker compose up -d --build
docker exec -it dvadmin3-django python manage.py migrate
docker exec -it dvadmin3-django python manage.py init
docker exec -it dvadmin3-django python manage.py nas_seed_demo
```

Celery container uses `--pool=solo --concurrency=1` for PyTorch.

## Export & Reproducibility

Task export ZIP includes `config.yaml`, `summary.json`, metrics CSV, and `reproduce.sh`. Environment snapshot is stored on `NasTask.env_snapshot` when training starts.

## Add a New Algorithm

See [../add-algorithm.md](../add-algorithm.md) (Chinese; English PRs welcome).

## Contributing

See [../../CONTRIBUTING.md](../../CONTRIBUTING.md).
