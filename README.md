# 🧬 NAS Neural Architecture Search Platform

[![license](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE) [![python](https://img.shields.io/badge/python-%3E%3D3.11-green.svg)](https://python.org/) [![node](https://img.shields.io/badge/node-%3E%3D20.0-brightgreen)](web/.nvmrc)

**Visual NAS workbench**: pick from **22 built-in algorithms** and **20 datasets**, submit search jobs from the browser, watch live curves and architecture evolution, retrain from scratch, and compare results — no training scripts required.

[中文文档](README.zh.md) · [Quick Start (EN)](docs/en/quickstart.md) · [Algorithm Catalog](docs/algorithms.md) · [Add Algorithm](docs/add-algorithm.md) · [Contributing](CONTRIBUTING.md) · [Roadmap](docs/ROADMAP.md) · [Changelog](CHANGELOG.md)

> Admin shell: [django-vue3-admin](https://gitee.com/huge-dream/django-vue3-admin) (RBAC / menus / users). NAS core lives in [`backend/plugins/nas/`](backend/plugins/nas/README.md) and `web/src/views/nas/`. See [LICENSE-NOTES](docs/LICENSE-NOTES.md).

---

## ✨ Key Features

| Feature | Description |
| --- | --- |
| 🧠 Algorithm Management | 22 built-in algorithms across 7 families; hyperparameter schema (type/range/default) auto-renders forms. Create new algorithms in the UI — runner scaffold is generated automatically. |
| 🎚️ Presets | `quick` (CPU, minutes) / `demo` (CPU, observe weight divergence) / `paper` (near paper scale, GPU recommended) for search and retrain. |
| 📦 Dataset Management | 20 datasets: CIFAR-10/100, MNIST family, SVHN, STL-10, Tiny-ImageNet, ImageNet-16/10/100/1k, transfer sets (Food-101, Pets, DTD, Cars, Aircraft, Places365) and custom `ImageFolder`. Public sets auto-download; ImageNet-1k/100/10 need a local path, ImageNet-16 needs the NAS-Bench-201 data pack. |
| 🚀 Task Submission | One-click "algorithm + dataset + params" with parameter validation, task-type compatibility checks and retrain-scale alignment checks. |
| ⚙️ Async Training | Celery when Redis is up (start a Worker, solo pool); falls back to a background thread otherwise. Live progress, logs, heartbeat, cancel. |
| 🔁 Retrain Evaluation | After search, retrain the derived architecture from scratch and evaluate on the official test set — retrain accuracy is the main result. |
| 📈 Visualization | Training curves, DARTS alpha-evolution heatmap, discrete cell / architecture diagrams, candidate-sample histograms, multi-objective Pareto front, parallel coordinates. |
| 🧪 Experiment Groups | Batch-submit multiple seeds, auto-aggregate mean±std; group status tracking. |
| ⚖️ Task Comparison | Multi-task compare with baseline peers, comparison report export. |
| 📤 Export & Reproducibility | Result ZIP (config / summary / metrics CSV / `reproduce.sh`), env snapshot, CLI `nas_submit` / `nas_reproduce`, optional TensorBoard. |
| 🗄️ History & Audit | Tasks, metrics, architectures persisted; operation audit and structured logs. |
| 🔌 Plugin Ecosystem | Third-party algorithms register via setuptools `entry_points` (`nas.algorithms`) — no fork needed. |

## 🧪 Built-in Algorithms (22)

Full catalog with papers, params and capabilities: [docs/algorithms.md](docs/algorithms.md).

| Family | Algorithms |
| --- | --- |
| Differentiable (gradient-based) | [DARTS](https://arxiv.org/abs/1806.09055) · [PC-DARTS](https://arxiv.org/abs/1907.05737) · [DrNAS](https://arxiv.org/abs/2006.10355) · [SNAS](https://arxiv.org/abs/1812.09926) |
| Reinforcement learning | [ENAS](https://arxiv.org/abs/1802.03268) · [NASNet](https://arxiv.org/abs/1707.07012) · [MnasNet](https://arxiv.org/abs/1807.11626) |
| Evolutionary | [RE](https://arxiv.org/abs/1802.01548) · [AmoebaNet](https://arxiv.org/abs/1802.01548) · Genetic Algorithm · Local Search |
| Multi-objective | NSGA-II · MOEA/D (accuracy ↑ vs params ↓, Pareto front) |
| Bayesian / neural predictor | GP-BO · [BANANAS](https://arxiv.org/abs/1910.11858) · [NPENAS](https://arxiv.org/abs/2003.12857) |
| Random baselines | RSPS (weight-sharing) · Random Search |
| Zero-cost proxies (training-free) | [SynFlow](https://arxiv.org/abs/2006.05467) · [NASWOT](https://arxiv.org/abs/2006.04647) · [SNIP](https://arxiv.org/abs/1810.02340) · [GraSP](https://arxiv.org/abs/2002.07376) |

> Zero-cost proxy scores rank candidates without training; they are **not** accuracy. Use retrain to verify.

## 🏃 Quick Start

Local development requires Python >= 3.11, Node.js >= 20 and Yarn Classic 1.22.22. If you need Yarn, run `npm install --global yarn@1.22.22`.

Run `make install` from the repository root to install Python dependencies and the frontend dependencies pinned in `web/yarn.lock`. Use `make install-backend` or `make install-web` to install them separately.

SQLite3 is the default database. MySQL 8.0, Redis (for Celery) and CUDA are optional. The `quick` and `demo` presets work on CPU.

```bash
cp .env.example .env                          # Docker users
cp backend/conf/env.example.py backend/conf/env.py
make install && make migrate && make init && make demo

make dev-backend    # terminal 1  (:8000)
make dev-worker     # terminal 2  (required when Redis is up; solo pool)
make dev-web        # terminal 3  (:8080)
```

Login **superadmin / admin123456** → **NAS Platform**. MNIST / CIFAR-10 and all built-in algorithms are seeded; `make demo` imports finished demo tasks with synthetic curves.

| Preset | Purpose |
| --- | --- |
| quick (CPU) | Run the whole flow in minutes |
| demo (CPU) | Observe architecture-weight divergence |
| paper | Near paper scale (GPU recommended) |

**Docker**: `make docker-up` → `make docker-init`. The Celery container already uses `--pool=solo --concurrency=1`.

```bash
docker compose up -d --build
docker exec -it dvadmin3-django python manage.py migrate
docker exec -it dvadmin3-django python manage.py init
docker exec -it dvadmin3-django python manage.py nas_seed_demo
# frontend http://127.0.0.1:8080 · backend http://127.0.0.1:8080/api
```

### Scripted experiments (CLI)

```bash
cd backend
python manage.py nas_submit --create --config export/config.json --phase search
python manage.py nas_submit --task-id 1 --phase retrain
python manage.py nas_reproduce --from-export nas-task-1.zip
# GPU queue worker: celery -A application worker -l info --pool=solo --concurrency=1 -Q nas_gpu
tensorboard --logdir logs/nas/tensorboard   # when params.tensorboard=true
```

## 📸 Screenshots

Demo GIFs are welcome via PR — recording guide and naming convention in [docs/screenshots/README.md](docs/screenshots/README.md). Run `make demo` to explore the UI locally meanwhile.

## 📁 Repository Layout

```
backend/plugins/nas/    # NAS core: models / views / services / algorithms / datasets / experiment / analysis
web/src/views/nas/      # NAS UI: algorithm / dataset / task / dashboard
docs/                   # quickstart, algorithm catalog, add-algorithm, roadmap, license notes
docker_env/             # Docker build context
```

## 📚 Documentation

- [Algorithm Catalog](docs/algorithms.md) — 22 algorithms, families, papers, presets, capabilities
- [Quick Start (EN)](docs/en/quickstart.md) · [接入新算法](docs/add-algorithm.md)
- [Plugin boundary](backend/plugins/nas/README.md) · [Roadmap](docs/ROADMAP.md) · [Changelog](CHANGELOG.md)
- [Contributing](CONTRIBUTING.md) · [Good First Issues](docs/GOOD_FIRST_ISSUES.md) · [License Notes](docs/LICENSE-NOTES.md)

## 🤝 Contributing & License

Issues and PRs welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) and our [Code of Conduct](CODE_OF_CONDUCT.md). Report vulnerabilities privately via [SECURITY.md](SECURITY.md). Apache-2.0, see [LICENSE](LICENSE) and [NOTICE](NOTICE); third-party attributions in [docs/LICENSE-NOTES.md](docs/LICENSE-NOTES.md).