# 接口自动化测试框架（Pytest + Requests + Flask Mock + Allure + CI）

面向接口回归的测试工程骨架：统一请求封装、YAML 数据驱动、JSON Schema 校验、接口与数据库双检、Allure 报告与 CI 质量门禁。业务场景为文章 / 商品 / 订单 / 评论 / 用户五个模块，全部由本地 Flask + SQLite Mock 提供，不依赖公网 API。

> 本项目基于开源仓库 [StillStream-ink/reqres-api-pytest-allure](https://github.com/StillStream-ink/reqres-api-pytest-allure) 二次开发。原作者实现了框架主干，本仓库在此基础上做了下述改造，改造内容与验证情况见下文。

---

## 一、项目定位

| 项 | 内容 |
|----|------|
| 定位 | 接口自动化回归框架，验证接口契约、数据落库一致性与参数边界行为 |
| 被测对象 | 本地 Flask + SQLite Mock，5 个业务模块，零外部依赖 |
| 技术栈 | Python 3.12、pytest、requests、Flask、SQLite、Allure、jsonschema、GitHub Actions |
| 报告 | Allure（步骤级附件）+ 质量门禁通过率统计 |
| 适用场景 | 接口回归、契约测试、参数边界与异常路径验证 |

---

## 二、我做了什么改造

1. **新增商品参数校验契约**（`common/mock_server.py`）
   为 `products` 增加 `discount` 字段（取值 0~1），并对 `POST /products`、`PUT /products/{id}` 增加入参校验：`name` 必须为非空字符串、`price` 必须为非负数字、`discount` 必须落在 0~1；不合规返回 `400` 与具体错误明细。`PUT` 按部分更新语义，只校验实际传入的字段。
2. **同步数据契约**（`config/schemas.py`、`config/api_data.yaml`）
   三个商品 Schema 增加 `discount` 必填与区间约束；接口定义补入 `discount` 示例值，保持「接口定义 → Schema → 用例」三层一致。
3. **新增边界与异常用例**（`cases/test_edge_cases.py`，8 条）
   覆盖异常入参（缺必填字段、负价格、价格类型非法）、边界值（价格 0、折扣 0、折扣 1、折扣越界）、幂等性（重复删除同一商品）。既有用例文件的功能用例未改动。
4. **新增 AI 用例草稿生成脚本**（`tools/gen_case_yaml.py`）
   读取 `config/api_data.yaml`，按模板生成可直接评审的 YAML 用例草稿到 `reports/`。未配置 `LLM_API_KEY` 时纯本地生成、不联网；配置后调用 OpenAI 兼容接口生成用例描述，调用失败自动回退本地模板。本地模板模式已实际跑通并产出用例草稿；真实大模型调用路径待配置 Key 后验证。
5. **修复既有安全问题**（`cases/test_mysql_demo.py`）
   移除硬编码的 MySQL 默认密码，改为仅从 `MYSQL_PASSWORD` 环境变量读取。
6. **重写本 README**，替换原项目的能力罗列，聚焦本仓库的实际改造与可验证证据。

---

## 三、本地运行（Windows + Git Bash）

### 1. 准备环境

```bash
git clone <你的仓库地址>
cd reqres-api-pytest-allure
python -m pip install -r requirements.txt
```

### 2. 运行测试

Mock 服务由 `conftest.py` 在 `dev` 环境自动拉起，无需手动启动。

```bash
# 全量回归
python -m pytest cases/ -v

# 仅新增的边界与异常用例
python -m pytest cases/test_edge_cases.py -v

# 切换到 test 环境
API_ENV=test python -m pytest cases/ -v
```

### 3. 生成 Allure 报告

```bash
allure serve allure-results
```

### 4. 质量门禁

```bash
python common/quality_gate.py
```

通过率低于阈值（默认 90%）时脚本以非零退出码结束，可阻断 CI。跳过用例不计入通过率分母。

### 5. AI 用例草稿生成

```bash
# 本地模板模式，不联网
python tools/gen_case_yaml.py

# 真实模型模式，Key 只走环境变量
export LLM_API_KEY="你的 Key"
python tools/gen_case_yaml.py
```

可选环境变量：`LLM_MODEL`（默认 `gpt-4o-mini`）、`LLM_BASE_URL`（默认 `https://api.openai.com/v1`）。生成的 YAML 位于 `reports/generated_cases_<timestamp>.yaml`，属草稿，需人工评审后再合并。

> 仓库不包含任何 API Key。`.env`、`allure-results/`、`reports/` 均不入库。

---

## 四、模块与用例覆盖

既有用例（仅 `test_mysql_demo.py` 修复了硬编码密码，其余功能用例未改动）：

| 文件 | 内容 |
|------|------|
| `cases/test_api_demo.py` | 文章 / 商品 / 订单 / 评论的 CRUD、Schema 校验、接口与数据库双检 |
| `cases/test_api_data_driven.py` | 文章模块 YAML 数据驱动、响应结构校验、业务链路 |
| `cases/test_user_flow.py` | 帖子与用户全流程、404 异常、空 body 兼容、非法 ID 参数化（默认跳过） |
| `cases/test_mysql_demo.py` | MySQL 落库一致性（当前 Mock 使用 SQLite，默认跳过） |
| `cases/test_performance.py` | 性能相关用例 |

本次新增 `cases/test_edge_cases.py`，共 8 条：

| 类别 | 用例 | 断言 |
|------|------|------|
| 异常入参 | `test_create_product_missing_name` | 缺 `name` 返回 400 |
| 异常入参 | `test_create_product_negative_price` | 负价格返回 400 |
| 异常入参 | `test_create_product_price_wrong_type` | 字符串价格返回 400 |
| 边界值 | `test_create_product_zero_price` | 价格 0 创建成功且原值保留 |
| 边界值 | `test_create_product_discount_zero` | 折扣 0 合法 |
| 边界值 | `test_create_product_discount_full` | 折扣 1 合法 |
| 边界值 | `test_create_product_discount_out_of_range` | 折扣 1.01 返回 400 |
| 幂等性 | `test_delete_product_twice` | 首次 200，二次 404 |

**未纳入**的两类场景及原因：

- 越权 403：当前 Mock 无鉴权与资源归属契约，新增该场景需要改动公开签名，超出本次范围。
- 额外数据库双检：既有用例已覆盖文章 / 商品 / 订单 / 评论的创建与更新落库校验，重复编写无增量价值。

---

## 五、报告与 CI 配置

Allure 报告按 Feature / Story 组织，每个用例内含请求、响应、数据库记录与 Schema 校验步骤附件，失败可直接定位到具体环节。

- 报告执行环境信息由 `conftest.py` 自动写入 `allure-results/environment.properties`。
- 本地报告产物：`allure-results/`，通过 `allure serve` 查看。
- CI：已配置 GitHub Actions 流水线：push / PR 触发回归，质量门禁在通过率低于阈值时阻断流水线。运行记录以仓库 Actions 页面为准。
- Docker 版流水线为手动触发，本地已用 Docker Compose 实测通过（见下方 Docker 实测）。

### 实测结果

| 项 | 内容 |
|----|------|
| 命令 | `python -m pytest cases/ -v` |
| 结果 | 67 passed, 5 skipped, 0 failed |
| 耗时 | 约 9–17s（两次实测 8.67s / 17.05s，受冷启动影响） |
| 环境 | Windows + 本地 Flask Mock（SQLite） |
| 测试日期 | 2026-12-07、2026-12-08 两次实测 |

5 条 skipped 均来自 `test_user_flow.py` 的既有条件跳过（需设置 `RUN_SKIPPED=1` 才执行），非本次改动引入。

> 说明：以上数字均来自本机实际执行输出，未经估算。

**Docker 实测**（2026-12-08）：`docker compose up -d --build` 编排通过，`api_test_mysql` 状态 healthy、`api_test_mock` 就绪、`api_test_runner` 退出码 0；容器内执行全量用例输出 `72 passed in 18.45s`（容器内 `RUN_SKIPPED=1`，5 条条件跳过用例一并执行）。CI 环境的 Docker 流水线尚未触发。

**Allure 报告概览**（`allure generate allure-results -o allure-report --clean` 生成，图中 72 用例 = 67 通过 + 5 跳过，与上方实测结果一一对应）：

![Allure 报告概览](docs/images/allure-overview.png)

---

## 六、来源与真实接口待验证说明

- **代码来源**：框架主干来自 [StillStream-ink/reqres-api-pytest-allure](https://github.com/StillStream-ink/reqres-api-pytest-allure)，本仓库为二次开发，改造点见第二节。
- **验收方式**：全部验收基于本地 Mock 服务与公开接口路径，未执行真实业务系统的端到端验证。
- **真实业务接口待阶段 1 验证**：当前所有结论仅适用于 Mock 实现；对接真实服务后，需重新确认状态码、错误响应体结构与字段约束，尤其是本次新增的 400 校验分支与 `discount` 字段。
- **密钥与敏感信息**：测试脚本中的数据库凭据从环境变量读取；`docker-compose.yml` 中的密码仅为本地 Mock 容器的示例值，不涉及真实系统凭据。

---

## 许可证与致谢

上游仓库未声明开源许可证。二次开发前请自行确认上游使用条款；本仓库保留来源链接与致谢。
