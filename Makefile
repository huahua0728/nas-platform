.PHONY: help install install-backend install-web migrate init demo dev-backend dev-worker dev-web test docker-up docker-init

BACKEND_DIR := backend
# 优先使用 backend/venv（在 backend 目录内相对路径为 venv/bin/...）
ifeq ($(wildcard $(BACKEND_DIR)/venv/bin/python),)
  PYTHON := python3
  PIP := pip3
else
  PYTHON := venv/bin/python
  PIP := venv/bin/pip
endif

help:
	@echo "NAS 平台常用命令:"
	@echo "  make install          安装前后端依赖"
	@echo "  make install-backend  仅安装后端依赖"
	@echo "  make install-web      按 web/yarn.lock 安装前端依赖"
	@echo "  make migrate          数据库迁移"
	@echo "  make init             初始化菜单/数据集/算法"
	@echo "  make demo             导入演示任务(合成曲线)"
	@echo "  make test             运行 NAS 单元测试"
	@echo "  make dev-backend      启动 Django (8000)"
	@echo "  make dev-worker       启动 Celery Worker (solo)"
	@echo "  make dev-web          启动前端 dev server"
	@echo "  make docker-up        Docker Compose 启动"
	@echo "  make docker-init      Docker 内 migrate + init + demo"

install: install-backend install-web

install-backend:
	cd $(BACKEND_DIR) && $(PIP) install -r requirements.txt

install-web: web/yarn.lock
	cd web && yarn install --frozen-lockfile --non-interactive

migrate:
	cd $(BACKEND_DIR) && $(PYTHON) manage.py migrate

init:
	cd $(BACKEND_DIR) && $(PYTHON) manage.py init

demo:
	cd $(BACKEND_DIR) && $(PYTHON) manage.py nas_seed_demo

test:
	cd $(BACKEND_DIR) && $(PYTHON) manage.py test nas

dev-backend:
	cd $(BACKEND_DIR) && $(PYTHON) manage.py runserver 0.0.0.0:8000

dev-worker:
	cd $(BACKEND_DIR) && $(PYTHON) -m celery -A application worker -l info --pool=solo --concurrency=1

dev-web:
	cd web && yarn dev

docker-up:
	cp -n .env.example .env 2>/dev/null || true
	docker compose up -d --build

docker-init:
	docker exec -it dvadmin3-django python manage.py migrate
	docker exec -it dvadmin3-django python manage.py init
	docker exec -it dvadmin3-django python manage.py nas_seed_demo
