FROM registry.cn-zhangjiakou.aliyuncs.com/dvadmin-pro/dvadmin3-base-backend:latest
WORKDIR /backend
COPY ./backend/ .
RUN awk 'BEGIN { cmd="cp -i ./conf/env.example.py   ./conf/env.py "; print "n" |cmd; }'
RUN python3 -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple/ -r requirements.txt
# NAS 训练依赖 PyTorch, 须 solo 单进程; prefork 易导致 running 卡死
CMD ["celery", "-A", "application", "worker", "-l", "info", "--pool=solo", "--concurrency=1", "--autoreload"]

