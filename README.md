# 目镜谱 · 校际光学目镜倍率互认

青晖学校光学社和河实中学物理准备室共用一套课堂投影工位。两校器材员一直凭目镜标称倍率确认替代件，导致插套直径不合、中心测量掩盖视野边缘偏差、以及未记录格栅量值溯源。系统接收惰性玻璃刻线片的实验记录和两校借用窗口，拟合边缘倍率，签互认证书后再核对实际编号和孔径封箱。

| 身份 | 业务活动 |
|---|---|
| operator | 录入刻线读值、配对与提交曲线拟合，核序号并封箱 |
| admin | 登记学校、目镜及刻线片，独立核对并签互认证书 |
| viewer | 查看器材、证据、曲线结果和套件回执 |

## 当班操作

1. 08:30 两校取 `GRID-Q15` 测试片，其名义刻度间距为 50 μm，溯源号 `STONE-SCALE-Q15`。
2. 08:37 在半径 0、0.2、0.4、0.5、0.6、0.8、1.0 各抄一次输出格间距。
3. 08:50 收到青晖 `QH-E10-SCAN-grid.csv` 和河实 `HS-E10-SCAN-grid.csv`。
4. 09:00 核对两只 10 倍目镜的 23.20 mm 平口接头，登记借用。
5. 09:10 提交正交二次曲线比较，查看五处公共半径的两校倍率。
6. 09:15 主管对半径 0.5 取中场见证，读 10.01 倍与 10.04 倍，签成证书。
7. 09:20 值班员检查 23.20 mm 套筒与实物序号 `QH-E10`，加封条。
8. 09:30 校际值班表读取证书和箱封，出借日接收有据可查。

演示初始化预置两校、四只目镜、七点表计及一块非生物刻线标准。有一只不同直径的目镜和一只倍率偏移的目镜，可复现拒绝过程。

## 运行与请求

```sh
cp .env.example .env
docker compose config --quiet
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
```

用 `docker compose port gateway 80` 查网关地址，`GET /health` 查服务，`GET /openapi.json` 查接口字段。通过 `POST /auth/login` 传入 `username`、`password` 获取 Bearer Token。演示账号 `admin`、`operator`、`viewer` 的密码依次为 `admin-wangxu-demo`、`operator-wangxu-demo`、`viewer-wangxu-demo`。

读取 `GET /optical-inventory`、`GET /grid-scans/{code}`。运营人员用 `POST /optical-pairs` 创建申请，在子路由 `/curve-jobs` 提交计算并轮询 `GET /jobs/{id}`。管理员在 `/certificates` 签认，运营人员随后在 `/loan-kits` 封箱。 `GET /optical-pairs/{code}` 返回交接案卷。

| 组件 | 职责 |
|---|---|
| Python 3.12 / FastAPI | 计量导入、角色和校际交接 |
| NumPy | Chebyshev 正交拟合和误差计算 |
| PostgreSQL | 仪器、刻线片、读数及证书 |
| Redis | worker 心跳 |
| Nginx | API 网关 |
| Docker Compose | 五组件启动与健康检查 |

`.env.example` 含网关、API、数据库、JWT 等设置，`SEED_DEMO=false` 关闭自动初始化。`DEMO_ADMIN_PASSWORD`、`DEMO_OPERATOR_PASSWORD`、`DEMO_VIEWER_PASSWORD` 用于覆盖初次演示密码。可在 `backend/` 安装 `requirements.txt`，设置 `DATABASE_URL`、`REDIS_URL`、`JWT_SECRET`、`PROJECT_ID` 后分别运行 `uvicorn main:app` 和 `python -m core.queue_worker`。数据库与 Redis 可以用 Compose 起。

## 计算和目录

按有效输出间距除以标准片证书间距得到局部倍率。将半径由标记百分数换成 [0,1]，在该定义域内为每件器材拟合二阶 Chebyshev 多项式。用五个共同位置评估相对标称倍率的差距，并记录各半径处的曲线偏离、每件器材拟合误差和输入 SHA-256。两校最大差距大于标称倍率的 1.2%、最大标称偏移大于 2%、或拟合均方根误差大于 0.08 倍均持有待复检。证书签发还要求半径 0.5 的独立核对。

`backend/domain/` 包含器材、刻线读数、互认、借用。`backend/migrations/` 存相关 SQL。孔径和套筒枚举位于 `domain/contracts.py`，数据库约束见迁移 010。拟合与装箱规则在 `response_curve.py`、`optical_comparison.py`、`loan_kits.py`。MIT License，见 [LICENSE](LICENSE)。

## 成批复核（借前整批判定）

`POST /batch-reviews` 从原配对案卷（`optical_pairs` 的 `pair_codes`）发起整批复核，复用 GRID-Q15 证据和同一套 Chebyshev 二级拟合，在一个同步事务内完成并返回每只借出目镜的去向：

| 判定 | 条件 | 理由码 |
|---|---|---|
| `lendable` 可借出 | 单只自身标称偏移 ≤2%、拟合稳定，且在 `scan_window_days`（默认 30 天）内有复扫 | `batch_systematic_difference_watch`（整批都超 1.2% 时仅作批次提示，不落逐只坏名） |
| `retest_required` 待复测 | 单只无异常，但窗口期内没有复扫记录 | `missing_fresh_rescan` |
| `cannot_lend` 不能借出 | 单只标称偏移 >2%（`nominal_offset`）或拟合 RMSE >0.08 倍（`unstable_response_fit`） | 对应单只异常码 |

整批所有配对的跨校差异都超过 1.2% 时，结果置 `batch_systematic_difference=true`，按批次级系统性偏差留痕，不会把任何一只单只正常的目镜判坏；单只异常仍直接拦下。复核只写 `batch_reviews`、`batch_review_pairs` 两张新表，不触碰 `mutual_certificates` 与 `interschool_kits`；事务失败整体回滚，已签发证书和封箱记录原样保留。同一复核编码重发为幂等重试，直接返回已存快照，不重新计算也不重复占用借用名额。`GET /batch-reviews/{code}` 取回历史复核。`backend/tests/` 覆盖 24 对（19 可借、4 待复测、1 不能借）分类、3 秒内返回、幂等重试与失败回滚。

## 目录结构

```text
├── backend/                       FastAPI 应用、业务处理和后台任务
│   ├── main.py                    应用入口，注册 API 路由并在启动时执行数据库迁移
│   ├── Dockerfile                 构建 API 和 worker 共用的 Python 镜像
│   ├── requirements.txt           Python 依赖清单
│   ├── core/                      运行配置、权限、数据库、审计与任务队列
│   │   ├── config.py              读取数据库、Redis 和应用运行配置
│   │   ├── auth_routes.py         登录和身份查询接口
│   │   ├── jobs.py                后台任务入队与状态查询
│   │   └── queue_worker.py        从 PostgreSQL 取任务，执行后记录结果并更新 Redis 心跳
│   ├── domain/                    光学器材、格栅证据、倍率复测与跨校借用
│   │   ├── routes.py              业务 API 的路由入口
│   │   ├── grid_evidence.py       保存测试格栅量值和溯源证据
│   │   ├── response_curve.py      拟合目镜倍率随视场变化的曲线
│   │   ├── pair_compatibility.py  核验借用目镜及物理插套是否兼容
│   │   ├── loan_kits.py           整理跨校借用套件与交接记录
│   │   ├── tasks.py               为 worker 注册本项目的异步任务
│   │   └── seed.py                准备业务演示数据
│   ├── migrations/                按编号执行的 PostgreSQL 迁移，覆盖光学库存、倍率测量和跨校互认
│   │   └── 001_core.sql           创建账号、审计事件和任务队列表
│   └── scripts/                   演示环境初始化命令
│       └── seed_demo.py           初始化演示账号并导入业务样例
├── gateway/                       Nginx 网关配置
│   └── default.conf               转发 HTTP 请求到 API，并限制登录频率
├── .env.example                   本地启动所需的环境变量示例
└── docker-compose.yml             编排网关、API、worker、PostgreSQL 与 Redis
```
