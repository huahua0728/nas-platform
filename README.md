# 🧬 NAS Neural Architecture Search Platform

[![license](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE) [![python](https://img.shields.io/badge/python-%3E%3D3.11-green.svg)](https://python.org/) [![node](https://img.shields.io/badge/node-%3E%3D20.0-brightgreen)](web/.nvmrc)

**Visual NAS workbench**: submit DARTS jobs from the browser, watch live curves and architecture evolution, retrain and compare on the test set.

> Admin shell: [django-vue3-admin](https://gitee.com/huge-dream/django-vue3-admin). NAS plugin boundary: [`backend/plugins/nas/`](backend/plugins/nas/README.md).

[Quick Start (EN)](docs/en/quickstart.md) · [Add Algorithm](docs/add-algorithm.md) · [Contributing](CONTRIBUTING.md) · [Roadmap](docs/ROADMAP.md) · [Good First Issues](docs/GOOD_FIRST_ISSUES.md)

---

## 📸 Demo flow (screenshot placeholders)

| Create task | Live curves | Arch evolution | Retrain compare |
|:---:|:---:|:---:|:---:|
| ![create](docs/screenshots/01-create-task.gif) | ![curves](docs/screenshots/02-live-curves.gif) | ![evolution](docs/screenshots/03-arch-evolution.gif) | ![compare](docs/screenshots/04-retrain-compare.gif) |

See [docs/screenshots/README.md](docs/screenshots/README.md) to contribute GIFs.

---

## 🧬 NAS Platform

This repo extends django-vue3-admin with an **out-of-the-box NAS experimentation platform** — no training scripts required.

### ✨ Key Features

| Feature | Description |
| --- | --- |
| 🧠 Algorithm Management | Register NAS algorithms and define a hyperparameter schema (type/range/default). Ships with [DARTS](https://arxiv.org/abs/1806.09055). |
| 📦 Dataset Management | `migrate` / `init` seeds MNIST and CIFAR-10 (`code` must be `mnist` / `cifar10` for DARTS). Empty path auto-downloads on first train. |
| 🚀 Task Submission | Pick "algorithm + dataset + params" and submit in one click, with automatic parameter validation and algorithm-dataset compatibility checks. |
| ⚙️ Async Training | Celery when Redis is up (start a Worker); falls back to a background thread if Redis is down. Live progress, logs, heartbeat. |
| 📈 Result Visualization | Curves, architecture diagram, multi-task compare. Treat retrain test-set accuracy as the main result; search acc is supernet validation. |
| 🗄️ History Storage | Tasks, metrics and architectures are persisted and can be revisited anytime. |
| 📝 Operation Logs | Records key operations such as task submission and termination. |

### 🧪 Integrated Algorithm

- **DARTS** (Differentiable Architecture Search): the only runnable algorithm today. Differentiable search for image classification (first- / second-order), exports the cell and architecture diagram; after search you can retrain the discrete net from scratch on the official test set.

### 🏃 Quick Start

```bash
cp .env.example .env
cd backend && cp conf/env.example.py conf/env.py
make install && make migrate && make init && make demo

make dev-backend    # terminal 1
make dev-worker     # terminal 2 (solo pool if Redis is up)
make dev-web        # terminal 3
```

Login **superadmin / admin123456** → **NAS Platform**. `make demo` seeds a completed task with synthetic curves.

Full English guide: [docs/en/quickstart.md](docs/en/quickstart.md)

---

## Admin shell (django-vue3-admin)

RBAC, menus, users, and operation logs come from dvadmin. NAS code lives under `backend/plugins/nas/` and `web/src/views/nas/`. See [docs/LICENSE-NOTES.md](docs/LICENSE-NOTES.md).

## core function

1. 👨‍⚕️Menu Management: Configure system menus, operation permissions, button permission flags, backend interface permissions, etc.
2. 🧑‍⚕️Department Management: Configure system organizational structure (company, department, role).
3. 👩‍⚕️Role Management: Role menu permission assignment, data permission assignment, set role-based data scope permissions by department.
4. 🧑‍🎓Button Permission Control: Authorize role-specific button permissions and interface permissions, enabling authorization of data scope for each interface.
5. 🧑‍🎓Field Column Permission Control: Authorize page field display permissions, specifically for the display permissions of a certain column.
6. 👨‍🎓User Management: Users are system operators, and this function is mainly used for system user configuration.
7. 👬API Whitelist: Configure interfaces that do not require permission verification.
8. 🧑‍🔧Dictionary Management: Maintain frequently used and relatively fixed data in the system.
9. 📁File Management: Unified management of all files, images, etc., on the platform.
10. 🗓️Operation Logs: Record and query logs for normal system operations and exceptional system information.
11. 🔌[Plugin Market](https://bbs.django-vue-admin.com/plugMarket.html): Applications and plugins developed based on the Django-Vue-Admin framework.

## plugins market 🔌

Updating...

## Repository Branch Explanation 💈
Main Branch: master (stable version)
Development Branch: develop

## before start project you need:

~~~
Python >= 3.11.0 (Minimum version 3.9+)
Node.js >= 20.0 (Required by Vite5 & deps, see web/.nvmrc)
Mysql >= 8.0 (Optional, default database: SQLite3, supports 5.7+, recommended version: 8.0)
Redis (Optional, latest version; required for Celery async training)
~~~

## frontend♝

```bash
# clone code
git clone https://gitee.com/huge-dream/django-vue3-admin.git

# enter code dir
cd web

# install dependence
npm install yarn
yarn install --registry=https://registry.npm.taobao.org

# Start service
yarn run dev
# Visit http://localhost:8080 in your browser
# Parameters such as boot port can be configured in the #.env.development file
# Build the production environment
# yarn run build
```

## backend💈

~~~bash
1. enter code dir cd backend
2. copy ./conf/env.example.py to ./conf dir，rename as env.py
3. in env.py configure database information
 mysql database recommended version: 8.0
 mysql database character set: utf8mb4
4. install pip dependence
 pip3 install -r requirements.txt
5. Execute the migration command:
 python3 manage.py makemigrations
 python3 manage.py migrate
6. Initialization data
 python3 manage.py init
7. start backend
 python3 manage.py runserver 0.0.0.0:8000
8. In another terminal, start a Celery Worker (required if Redis is running, otherwise NAS tasks stay queued)
 celery -A application worker -l info --pool=solo --concurrency=1
or uvicorn :
  uvicorn application.asgi:application --port 8000 --host 0.0.0.0 --workers 8
~~~

### visit backend swagger

* visit url：[http://localhost:8080](http://localhost:8080) (The default address is this one. If you want to change it, follow the configuration file)
* account：`superadmin` password：`admin123456`

### docker-compose

~~~shell
docker-compose up -d
# Initialize backend data (first execution only)
docker exec -ti dvadmin3-django bash
python manage.py makemigrations 
python manage.py migrate
python manage.py init
exit

frontend url：http://127.0.0.1:8080
backend url：http://127.0.0.1:8080/api
# Change 127.0.0.1 to your own public ip address on the server
account：`superadmin` password：`admin123456`

# docker-compose stop
docker-compose down
#  docker-compose restart
docker-compose restart
#  docker-compose on start build
docker-compose up -d --build
~~~

## Demo screenshot✅

![image-01](https://foruda.gitee.com/images/1701348994587355489/1bc749e7_5074988.png)

![image-02](https://foruda.gitee.com/images/1701349037811908960/80d361db_5074988.png)

![image-03](https://foruda.gitee.com/images/1701349224478845203/954f0a7b_5074988.png)

![image-04](https://foruda.gitee.com/images/1701349248928658877/64926724_5074988.png)

![image-05](https://foruda.gitee.com/images/1701349259068943299/1306ba40_5074988.png)

![image-06](https://foruda.gitee.com/images/1701349294894429495/e3b3a8cf_5074988.png)

![image-07](https://foruda.gitee.com/images/1701350432536247561/3b26685e_5074988.png)

![image-08](https://foruda.gitee.com/images/1701350455264771992/b364c57f_5074988.png)

![image-09](https://foruda.gitee.com/images/1701350479266000753/e4e4f7c5_5074988.png)

![image-10](https://foruda.gitee.com/images/1701350501421625746/f8dd215e_5074988.png)


