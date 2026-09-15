# 🧬 NAS 神经架构搜索平台

[![license](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE) [![python](https://img.shields.io/badge/python-%3E%3D3.11-green.svg)](https://python.org/) [![node](https://img.shields.io/badge/node-%3E%3D20.0-brightgreen)](web/.nvmrc)

**可视化 NAS 实验工作台**：Web 界面选择算法与数据集、提交 DARTS 搜索、实时查看训练曲线与架构演化、重训评估与多任务对比。

> 管理底座：[django-vue3-admin](https://gitee.com/huge-dream/django-vue3-admin)（RBAC / 菜单 / 用户），NAS 核心代码边界见 [`backend/plugins/nas/`](backend/plugins/nas/README.md)。

[English Quick Start](docs/en/quickstart.md) · [接入新算法](docs/add-algorithm.md) · [贡献指南](CONTRIBUTING.md) · [路线图](docs/ROADMAP.md) · [Good First Issues](docs/GOOD_FIRST_ISSUES.md)

---

## 📸 演示流程（截图/GIF 占位）

> 欢迎 PR 补充真实 GIF，规范见 [docs/screenshots/README.md](docs/screenshots/README.md)

| 创建任务 | 曲线实时更新 | 架构演化 | 重训对比 |
|:---:|:---:|:---:|:---:|
| ![创建任务](docs/screenshots/01-create-task.gif) | ![曲线](docs/screenshots/02-live-curves.gif) | ![演化](docs/screenshots/03-arch-evolution.gif) | ![对比](docs/screenshots/04-retrain-compare.gif) |
| 选择 DARTS + MNIST + 快速验证 | 详情页轮询指标 | Alpha 热力图 / 离散 cell | 重训测试集精度为主结论 |

*（占位图：提交 GIF 后自动显示；可先 `make demo` 本地体验演示任务）*

---

## 🧬 NAS 神经架构搜索平台

本仓库在 django-vue3-admin 之上扩展**开箱即用的 NAS 实验平台**。研究者通过 Web 界面提交搜索任务、查看训练曲线与架构，无需手写训练脚本。

### ✨ 核心能力

| 能力 | 说明 |
| --- | --- |
| 🧠 算法管理 | 注册 NAS 算法并定义超参数 Schema（类型/范围/默认值），内置 [DARTS](https://arxiv.org/abs/1806.09055) |
| 📦 数据集管理 | `migrate` / `init` 预置 MNIST、CIFAR-10（`code` 须为 `mnist` / `cifar10` 才能被 DARTS 识别），路径留空时首次训练自动下载 |
| 🚀 任务提交 | 一键选择「算法 + 数据集 + 参数」提交，自动校验参数合法性与算法-数据集兼容性 |
| ⚙️ 异步训练 | Redis 可用时走 Celery（需另开 Worker）；无 Redis 时降级为后台线程。实时进度、训练日志、心跳监测 |
| 📈 结果可视化 | 训练/验证曲线、架构图、多任务对比。对比主结论看重训测试集精度，搜索 acc 是超网验证集结果 |
| 🗄️ 历史存储 | 任务、指标与架构信息全部持久化，随时回看 |
| 📝 操作日志 | 记录任务提交、终止等关键操作 |

### 🧪 已集成算法

- **DARTS**（Differentiable Architecture Search）：目前唯一可跑通的算法。面向图像分类，支持二阶 / 一阶近似，可导出 cell 结构与架构图；搜索完成后可按该结构从头重训，用测试集评估。

### 🏃 快速开始

```bash
# 一键命令（见 Makefile）
cp .env.example .env                    # Docker 用户
cd backend && cp conf/env.example.py conf/env.py
make install && make migrate && make init && make demo

make dev-backend    # 终端 1 :8000
make dev-worker     # 终端 2（Redis 可用时，须 solo 池）
make dev-web        # 终端 3 前端
```

登录 **superadmin / admin123456** → 左侧 **「NAS 平台」**。MNIST、CIFAR-10 与 DARTS 已预置；`make demo` 会导入一条带曲线的演示任务。

| 预设 | 用途 |
|------|------|
| 快速验证(CPU) | 数分钟跑通流程 |
| 中间档(CPU) | 观察架构权重分化 |
| 标准配置 | 接近论文规模（建议 GPU） |

> Redis 已开时必须启动 Worker，否则任务一直排队。Worker 命令：`celery -A application worker -l info --pool=solo --concurrency=1`

**Docker**：`make docker-up` → `make docker-init`（详见下方 docker-compose 章节）。Celery 容器已配置 solo 池。

---

## 管理底座（django-vue3-admin）

本仓库复用 dvadmin 作为 **Web 管理壳**（用户/角色/菜单/操作日志等），NAS 业务集中在 `backend/plugins/nas/` 与 `web/src/views/nas/`。License 说明见 [docs/LICENSE-NOTES.md](docs/LICENSE-NOTES.md)。

## 内置功能（管理底座）

1.  👨‍⚕️菜单管理：配置系统菜单，操作权限，按钮权限标识、后端接口权限等。
2.  🧑‍⚕️部门管理：配置系统组织机构（公司、部门、角色）。
3.  👩‍⚕️角色管理：角色菜单权限分配、数据权限分配、设置角色按部门进行数据范围权限划分。
4.  🧑‍🎓按钮权限控制：授权角色的按钮权限和接口权限,可做到每一个接口都能授权数据范围。
5.  🧑‍🎓字段列权限控制：授权页面的字段显示权限，具体到某一列的显示权限。
7.  👨‍🎓用户管理：用户是系统操作者，该功能主要完成系统用户配置。
8.  👬接口白名单：配置不需要进行权限校验的接口。
9.  🧑‍🔧字典管理：对系统中经常使用的一些较为固定的数据进行维护。
10.  📁附件管理：对平台上所有文件、图片等进行统一管理。
11.  🗓️操作日志：系统正常操作日志记录和查询；系统异常信息日志记录和查询。
12.  🔌[插件市场 ](https://bbs.django-vue-admin.com/plugMarket.html)：基于Django-Vue-Admin框架开发的应用和插件。

##  插件市场 🔌
1. #### [dvadmin3-folw 后台审批流插件](https://bbs.django-vue-admin.com/plugMarket/139.html)

2. #### [dvadmin3 celery插件前端](https://bbs.django-vue-admin.com/plugMarket/134.html)

3. #### [dvadmin3 celery插件后端](https://bbs.django-vue-admin.com/plugMarket/133.html)

4. #### [dvadmin3-build插件](https://bbs.django-vue-admin.com/plugMarket/136.html)

5. #### [dvadmin3-uniapp](https://e.coding.net/dvadmin-private/code/dvadmin3-uniapp-app.git)

6. #### dvadmin3-folw-uniapp 审批(开发中，近期上线)



##  仓库分支说明 💈
主分支：master（稳定版本）
开发分支：develop


## 准备工作
~~~
Python >= 3.11.0 (最低3.9+版本)
nodejs >= 20.0 (Vite5及依赖要求, 见web/.nvmrc)
Mysql >= 8.0 (可选，默认数据库sqlite3，支持5.7+，推荐8.0版本)
Redis (可选，最新版; 启用Celery异步训练时需要)
~~~

## 前端♝

```bash
# 克隆项目
git clone https://gitee.com/huge-dream/django-vue3-admin.git

# 进入项目目录
cd web

# 安装依赖
npm install yarn
yarn install --registry=https://registry.npmmirror.com

# 启动服务
yarn build
# 浏览器访问 http://localhost:8080
# .env.development 文件中可配置启动端口等参数
# 构建生产环境
# yarn run build
```



## 后端💈

~~~bash
1. 进入项目目录 cd backend
2. 在项目根目录中，复制 ./conf/env.example.py 文件为一份新的到 ./conf 文件夹下，并重命名为 env.py
3. 在 env.py 中配置数据库信息
	mysql数据库版本建议：8.0
	mysql数据库字符集：utf8mb4
4. 安装依赖环境
	pip3 install -r requirements.txt
5. 执行迁移命令：
	python3 manage.py makemigrations
	python3 manage.py migrate
6. 初始化数据
	python3 manage.py init
7. 启动项目
	python3 manage.py runserver 0.0.0.0:8000
8. 另开终端启动 Celery Worker（本机 Redis 已开时必须，否则 NAS 任务会一直排队）
	celery -A application worker -l info --pool=solo --concurrency=1
或使用 uvicorn :
  uvicorn application.asgi:application --port 8000 --host 0.0.0.0 --workers 8
~~~
## 开发建议
前后端backend与web各自单独一个窗口打开进行开发

### 访问项目

- 访问地址：[http://localhost:8080](http://localhost:8080) (默认为此地址，如有修改请按照配置文件)
- 账号：`superadmin` 密码：`admin123456`





### docker-compose 运行

~~~shell
cp .env.example .env   # 修改 MYSQL_PASSWORD / REDIS_PASSWORD
docker compose up -d --build
# 初始化后端数据(第一次执行即可)
docker exec -ti dvadmin3-django bash
python manage.py makemigrations 
python manage.py migrate
python manage.py init
exit

前端地址：http://127.0.0.1:8080
后端地址：http://127.0.0.1:8080/api
# 在服务器上请把127.0.0.1 换成自己公网ip
账号：superadmin 密码：admin123456

# docker-compose 停止
docker-compose down
#  docker-compose 重启
docker-compose restart
#  docker-compose 启动时重新进行 build
docker-compose up -d --build
~~~



## 演示图✅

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

## 审批流插件

![输入链接说明](https://bbs.django-vue-admin.com/uploads/20250321/97fbbf29673edfd66a1edd49237791bb.png)

![输入链接说明](https://bbs.django-vue-admin.com/uploads/20250321/c43aa51278cbc478287c718d22397479.png)


![输入链接说明](https://bbs.django-vue-admin.com/uploads/20250321/9732a5cca9c1166d1a65c35e313ab90d.png)


![输入链接说明](https://bbs.django-vue-admin.com/uploads/20250321/3ca9dd0801ce76d21435abcc8a3d505a.png)

![输入链接说明](https://bbs.django-vue-admin.com/uploads/20250321/a87a8d2329ef66880af5b0f16c5ff823.png)



