# NAS Platform Quick Start (English)

Visual **Neural Architecture Search** workbench built on django-vue3-admin. **22 built-in algorithms** (differentiable / RL / evolutionary / multi-objective / Bayesian / zero-cost) and **20 datasets**. Submit search jobs from the browser, watch training curves and architecture evolution, retrain from scratch, and compare results.

Algorithm catalog (papers, params, capabilities): [../algorithms.md](../algorithms.md) (Chinese; English PRs welcome).

## Demo Flow

1. **Create task** — e.g. DARTS + MNIST + preset "Quick verify (CPU)"; any built-in algorithm works the same way
2. **Live curves** — Open task detail while running; metrics poll every 3s
3. **Architecture evolution** — DARTS alpha heatmaps during search (mid-range preset recommended); other families show candidate-sample histograms
4. **Retrain & compare** — After search, retrain on the test set; use **Compare** with retrain accuracy as the main metric. Multi-objective algorithms (NSGA-II / MOEA/D) render a Pareto front
5. **Experiment groups** — Batch-submit multiple seeds and read mean±std aggregates

Screenshots: see [../screenshots/README.md](../screenshots/README.md)

## Requirements

- Python >= 3.11
- Node.js >= 20
- Yarn Classic 1.22.22 (install it with `npm install --global yarn@1.22.22` if needed)
- Redis (optional; Celery async training)
- CUDA (optional; CPU works with quick/demo presets)

## Local Setup

Run `make install` from the repository root to install Python dependencies and the frontend dependencies pinned in `web/yarn.lock`. Use `make install-backend` or `make install-web` to install them separately.

```bash
git clone <your-repo-url>
cd <repo>

cp .env.example .env                          # Docker users
cp backend/conf/env.example.py backend/conf/env.py
make install && make migrate && make init && make demo

make dev-backend    # terminal 1 (:8000)
make dev-worker     # terminal 2 (required when Redis is up; solo pool)
make dev-web        # terminal 3 (:8080)
```

For manual setup, start each terminal in the repository root.

```bash
# Terminal 1
cd backend
cp conf/env.example.py conf/env.py
pip3 install -r requirements.txt
python3 manage.py migrate
python3 manage.py init
python3 manage.py nas_seed_demo   # optional DARTS/RSPS/SNAS/RE demo tasks with synthetic curves
python3 manage.py runserver 0.0.0.0:8000

# Terminal 2 (if Redis is running)
cd backend
celery -A application worker -l info --pool=solo --concurrency=1

# Terminal 3
cd web
yarn install --frozen-lockfile --non-interactive
yarn dev
```

Login: `superadmin` / `admin123456` → **NAS Platform** menu. MNIST / CIFAR-10 and all built-in algorithms are seeded; register more datasets in **Dataset Management** (public sets auto-download; ImageNet-1k/100/10 need a local path).

## Docker

```bash
cp .env.example .env
docker compose up -d --build     # or: make docker-up
docker exec -it dvadmin3-django python manage.py migrate
docker exec -it dvadmin3-django python manage.py init
docker exec -it dvadmin3-django python manage.py nas_seed_demo
# frontend http://127.0.0.1:8080 · backend http://127.0.0.1:8080/api
```

Celery container uses `--pool=solo --concurrency=1` for PyTorch.

## Export & Reproducibility

Task export ZIP includes config, `summary.json`, metrics CSV, and `reproduce.sh`. Environment snapshot is stored on `NasTask.env_snapshot` when training starts.

```bash
cd backend
python manage.py nas_submit --create --config export/config.json --phase search
python manage.py nas_submit --task-id 1 --phase retrain
python manage.py nas_reproduce --from-export nas-task-1.zip
tensorboard --logdir logs/nas/tensorboard   # when params.tensorboard=true
```

## Add a New Algorithm

See [../add-algorithm.md](../add-algorithm.md) (Chinese; English PRs welcome). Creating an algorithm in the UI auto-generates the runner scaffold; third-party packages can register via `entry_points` (`nas.algorithms`).

## Contributing

When changing frontend dependencies, run Yarn in `web/` and commit `web/yarn.lock` alongside `web/package.json`.

See [../../CONTRIBUTING.md](../../CONTRIBUTING.md).