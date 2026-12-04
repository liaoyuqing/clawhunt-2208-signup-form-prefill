# 会员小程序报名表单预填接口

工单 2208「会员空间平台 · 报名表单预填接口」交付工程。

单接口：`GET /api/mini/events/{event_id}/signup-form` —— 供小程序报名页自动带出会员资料、
展示活动报名须知与自定义问题，并按活动状态给出可否报名的判定。

## 一、运行环境与依赖

- Python 3.11 及以上（本次实测 3.11.9）。
- 依赖见 `requirements.txt` / `pyproject.toml`：FastAPI、Uvicorn、SQLAlchemy 2、pydantic 2、
  httpx、alembic；开发期另需 pytest，连 PostgreSQL 时另需 psycopg 3。
- 框架与存储：FastAPI + SQLAlchemy 2 + Alembic；目标数据库 PostgreSQL 16（开发与单测默认用内存 SQLite，零外部依赖即可跑通）。
- 密钥与配置一律只从环境变量读取，代码与仓库内不出现任何口令或令牌。
- 不引入向境外发送数据的第三方 SDK；出网依赖只有两个可配置的上游 HTTP 对接点，默认关闭。

安装：

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Linux/macOS:          source .venv/bin/activate
pip install -r requirements.txt
```

## 二、启动服务

先建库建表（连接串只从环境变量读）：

```bash
export DATABASE_URL="postgresql+psycopg://<user>:<password>@<host>:<port>/<db>"
alembic upgrade head
```

再起服务：

```bash
uvicorn app.main:app --port 8000
```

期望输出包含 `Uvicorn running on` 与 `Application startup complete.` 两行，端口为八千（正文不列回环地址）。
健康检查路径 `GET /healthz`，期望返回 `{"status":"ok"}`。

业务接口路径 `GET /api/mini/events/{event_id}/signup-form`，请求头 `X-Member-Id` 传会员标识
（桩模式下头值即会员 ID；接真实 IAM 后改用会话令牌头，见第六节对接点）。

可选命令行样例（不需要起服务，直接打印一份响应）：

```bash
python -m app.cli --seed-demo --member-id member-demo-001
```

该命令会建表、写入一条虚构演示活动与一份虚构会员档案，输出一份成功响应 JSON（退出码 0）；
把 --event-id 换成库里不存在的活动则输出 `{"code": "NOT_FOUND", ...}` 并以退出码 1 结束。

## 三、跑测试

```bash
python -m pytest -v tests
```

期望输出末行形如 `41 passed`，退出码 0。

一条命令同时跑用例并落证据日志：

```bash
python scripts/run_checks.py
```

该脚本把命令行、每条用例名、passed/failed 计数与退出码写入 `docs/checks/unit.log`。
PowerShell 环境另有 `scripts/run_form_tests.ps1`，作用相同。

连真实 PostgreSQL 16 跑同一套用例（可选）：

```bash
export TEST_DATABASE_URL="postgresql+psycopg://<user>:<password>@<host>:<port>/<db>"
export DB_SCHEMA="clawhunt_2208"
python -m pytest -v tests
```

此时夹具会在指定 schema 内先建后清表；测试数据全部为虚构数据。

## 四、目录结构

```
app/
  api/mini/signup_form.py     路由层：GET /api/mini/events/{event_id}/signup-form
  api/deps.py                 依赖装配：配置、会话、身份、档案来源、服务
  schemas/signup_form.py      响应模型：prefill / custom_questions / notice / need_review / consent_text
  services/signup_form_service.py 服务层：编排取活动 → 判状态 → 取档案 → 组装响应 → 泄漏自检
  domain/signup/policy.py     报名状态判定（身份 → 已报名 → 截止 → 结束 → 满员）
  domain/signup/questions.py  自定义问题归一化与题数截断
  domain/signup/sanitize.py    响应递归扫描，禁止联系方式外泄
  domain/signup/errors.py     领域异常与错误码
  clients/crm_profile.py      S2-CRM 会员档案接口桩与真实客户端（白名单四字段）
  clients/iam.py              S2-IAM 身份校验桩与真实客户端
  repositories/               仓储层：活动、报名记录查询
  models/                     数据模型：活动、报名记录、统一审计字段与软删除
  db/session.py               引擎与会话工厂
  config.py                   环境变量配置
  main.py                     应用装配与统一异常处理
  cli.py                      命令行样例输出
migrations/                   Alembic 迁移（建 events 与 event_signups）
tests/                        pytest 用例与夹具
scripts/                      证据生成脚本
docs/checks/                  机器可读证据日志
```

## 五、字段来源与对接点

### 5.1 prefill 四个字段

四个字段的取值全部来自会员档案（S2-CRM 会员数据中台），且只允许白名单四字段进入响应。
白名单常量定义在 `app/clients/crm_profile.py` 的 `PREFILL_WHITELIST`。

| 响应字段 | 档案字段 | 来源接口 | 桩实现 | 处理规则 |
| --- | --- | --- | --- | --- |
| `prefill.real_name` | `real_name` | 会员档案接口 `GET {CRM_PROFILE_BASE_URL}/api/v1/member-profiles/{member_id}` | `CrmProfileStub.fetch_profile()`（`app/clients/crm_profile.py`） | 有值 → `value` 为该值且 `editable=true`；缺失/为 None/空串 → `value=""` 且 `editable=true` |
| `prefill.company_name` | `company_name` | 同上 | 同上 | 同上 |
| `prefill.job_title` | `job_title` | 同上 | 同上 | 同上 |
| `prefill.industry` | `industry` | 同上 | 同上 | 同上 |

- 档案里存在但不在白名单内的字段（手机号、邮箱、微信号等）在档案层就被丢弃，
  `CrmProfileStub.fetch_profile()` 与 `HttpCrmProfileClient.fetch_profile()` 都不会把它们返回给业务层。
- 档案整体查不到时返回空的 `MemberProfile`，四个字段全部落为 `value=""`、`editable=true`。
- `editable` 的含义：预填只负责带出资料，用户可自行修正过期信息，故有值时同样为 `true`；
  档案值为空串时也是 `true`（本来就是空白待填）。`editable=false` 是留给上游锁定标记的扩展位——
  档案返回 `locked_fields` 且包含该字段（例如已实名核验、禁止本人修改）时才置 `false`；
  当前档案桩没有锁定标记，故四项均为 `true`。

### 5.2 custom_questions

- 来源：活动记录 `events.custom_questions`（JSON 列），由运营在活动配置里维护。
- 归一化与截断：`app/domain/signup/questions.py` 的 `load_questions()`。
  - 题量上限 5 题：活动配了超过 5 题时只保留前 5 题，并打一条 `question_truncated` 警告日志。
  - 题型支持 `text` / `single` / `multi`；`text` 的 `options` 为空数组、`max_length` 为正整数（未配置时默认 200）；
    `single` / `multi` 带 `options` 数组、`max_length` 为 0。
  - 每题输出 `id`、`label`、`required`、`options`、`max_length` 五个字段。

### 5.3 notice / consent_text / need_review

- `notice`：优先取活动记录上的 `notice`；活动未配置时用环境变量 `DEFAULT_SIGNUP_NOTICE` 的默认值。
- `consent_text`：优先取活动记录上的 `consent_text`；未配置时用环境变量 `DEFAULT_CONSENT_TEXT`，
  默认文案为「报名资料将提供给活动主办方用于签到与统计」。
- `need_review`：活动为闭门会（`access_level=closed_door`）时为 `true`，公开活动为 `false`。

### 5.4 身份（S2-IAM）

- `app/clients/iam.py` 的 `IamAuthenticator`：桩模式下从 `X-Member-Id`（或 `Authorization` 头）取会员标识；
  `http` 模式下调用 IAM 会话校验接口 `GET {IAM_BASE_URL}/api/v1/sessions/verify`，上游字段名以该接口返回为准。
- 未认证时 `AuthContext.is_authenticated` 为 `False`；访问闭门会返回 403 + `NEED_AUTH`。

### 5.5 切换到真实上游

只需设置环境变量，不改代码：

| 环境变量 | 作用 | 取值 |
| --- | --- | --- |
| `DATABASE_URL` | 数据库连接串 | 如 `postgresql+psycopg://...` |
| `DB_SCHEMA` | PostgreSQL 业务 schema（多租户隔离） | 如 `clawhunt_2208` |
| `CRM_PROFILE_MODE` | 档案来源模式 | `stub`（默认）/ `http` |
| `CRM_PROFILE_BASE_URL` | 会员档案服务地址 | 上游地址 |
| `CRM_PROFILE_TOKEN` | 会员档案服务访问令牌 | 上游签发值 |
| `IAM_MODE` | 身份校验模式 | `stub`（默认）/ `http` |
| `IAM_BASE_URL` | IAM 服务地址 | 上游地址 |
| `IAM_TOKEN` | IAM 服务访问令牌 | 上游签发值 |
| `DEFAULT_SIGNUP_NOTICE` | 活动未配须知时的默认文案 | 文本 |
| `DEFAULT_CONSENT_TEXT` | 活动未配授权文案时的默认文案 | 文本 |

## 六、接口契约

### 6.1 成功响应（200）

```json
{
  "prefill": {
    "real_name":    {"value": "测试会员甲", "editable": true},
    "company_name": {"value": "虚构科技有限公司", "editable": true},
    "job_title":    {"value": "产品经理", "editable": true},
    "industry":     {"value": "智能制造", "editable": true}
  },
  "custom_questions": [
    {"id": "q1", "type": "text", "label": "希望对接的资源类型", "required": true, "options": [], "max_length": 100},
    {"id": "q2", "type": "single", "label": "参会身份", "required": true, "options": ["企业决策人", "业务负责人"], "max_length": 0}
  ],
  "notice": "报名须知：活动开始前 10 分钟到场签到，迟到超过 15 分钟不予入场。",
  "need_review": true,
  "consent_text": "报名资料将提供给活动主办方用于签到与统计"
}
```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `prefill` | object | 恰好四个键：`real_name`、`company_name`、`job_title`、`industry`；每项含 `value`（字符串）与 `editable`（布尔） |
| `custom_questions` | array | 0–5 题；每题 `id`、`type`、`label`、`required`、`options`、`max_length` |
| `notice` | string | 报名须知文本 |
| `need_review` | boolean | 闭门会为 `true`，公开活动为 `false` |
| `consent_text` | string | 报名资料用途说明 |

### 6.2 错误响应

错误体统一为 `{"code": "<错误码>", "message": "<可读说明>"}`。

| HTTP | `code` | 触发条件 |
| --- | --- | --- |
| 422 | FastAPI 默认校验体 `{"detail": [...]}` | 路径参数类型不合法（框架自带校验，非本接口业务码） |
| 403 | `NEED_AUTH` | 未认证用户访问闭门会 |
| 404 | `NOT_FOUND` | 活动不存在或已被软删除 |
| 409 | `ALREADY_SIGNED` | 当前会员已报名该活动 |
| 409 | `SIGNUP_CLOSED` | 报名已截止 |
| 409 | `EVENT_ENDED` | 活动已结束 |
| 409 | `FULL` | 名额已满且该活动不开放候补 |
| 409 | `SIGNUP_BLOCKED` | 其他不可报名状态（兜底） |
| 500 | `CONTACT_LEAK` | 服务端自检发现响应体含联系方式，直接拒绝返回 |

## 七、联系方式防泄漏

这是本单最关键的一条硬规，做了三层保险：

1. **采集层白名单**：档案侧只透出 `PREFILL_WHITELIST` 四个字段，手机号/邮箱/微信号在档案层就被丢掉。
2. **服务层自检**：服务组装完响应后调用 `app/domain/signup/sanitize.py` 的 `assert_no_contact()`，
   递归遍历响应 JSON（dict / list / 字符串），命中即抛 `CONTACT_LEAK`，不把可疑响应发出去。
3. **用例层独立复核**：`tests/contact_guard.py` 是一份与业务实现无关的独立扫描器，
   `tests/test_signup_form_no_contact.py` 用它对 200 / 409 / 403 三种真实响应做递归断言，
   并用 8 种故意构造的泄漏载荷验证扫描器确实会变红。

扫描规则：键名按子串匹配（`phone`、`email`、`wechat`，大小写不敏感，任何层级都算）；
字符串按连续 11 位手机号正则匹配；掩码形态另有一条严格规则，只认 11 位的两种写法：
`138****1234`（4 位星号掩码 + 4 位尾号）与 `138-1234-5678` / `138 1234 5678`（分隔符）。
掩码按 4 位数字计、尾号必须正好 4 位，故 `138****12345`（合计 12 位）与 `138****800`（不足 7 位可见数字）都不算号码。
号码只在独立成词时判违规：match 前后紧邻字符都不是字母或数字才算命中，
嵌在字母数字串里的数字段（32 位十六进制 id、订单号 `order-A13812345678-X`）视为标识符，不算联系方式；
标点或空格包裹的真号码（`联系电话：13812345678。`）仍然拦下。

响应里可能出现的 UUID 标识（活动 id、自定义问题 id 等）不参与号码扫描：整串是标准 36 位
UUID 时只查键名、跳过号码正则，避免 UUID 里的数字段被误判成手机号。短路只对整串生效，
自由文本里嵌入 UUID 时仍按号码扫描（宁可多报）。

## 八、测试与证据

用例分四支，覆盖工单三条验收标准：

| 文件 | 覆盖内容 |
| --- | --- |
| `tests/test_signup_form_prefill.py` | AC1：四个字段各自缺失、整份档案缺失、值为 None/空串、字段齐全可编辑 |
| `tests/test_signup_form_block.py` | AC2：已报名、已截止、已结束、满员、未认证访问闭门会、未认证访问公开活动、活动不存在、判定优先级 |
| `tests/test_signup_form_no_contact.py` | AC3：200/409/403 三响应递归扫描 + 8 种反向对照 + 正常文案放行 + UUID 与十六进制 id 不误报 + 号码边界三例 |
| `tests/test_signup_form_contract.py` | 接口契约：顶层字段、prefill 结构、题数截断、题型约束、须知与授权文案 |

证据文件：

- `docs/checks/unit.log` —— 命令、Python 版本、passed/failed 计数、退出码、每条用例名与结果、pytest 输出尾部。
- `docs/checks/ac-states.log` —— 固定字段 `AC | 状态项 | 期望值 | 实测值 | 证据文件`，逐条对应三条 AC 与接口契约。
- `docs/checks/migration.log` —— Alembic 在 PostgreSQL 16.16 上的升级、降级与建表列清单。

## 九、数据模型

两张业务表都带统一审计字段：`id`（UUID 字符串主键）、`org_id`、`site_id`、`created_at`、
`created_by`、`updated_at`、`deleted_at`（软删除，查询一律过滤 `deleted_at IS NULL`）。

- `events`：活动主表，含 `access_level`（`public` / `closed_door`）、`status`（`ongoing` / `ended`）、
  `signup_open_at`、`signup_close_at`、`event_start_at`、`event_end_at`、`capacity`、`allow_waitlist`、
  `notice`、`consent_text`、`custom_questions`（JSON）。
- `event_signups`：报名记录表，含 `event_id`、`member_id`、`status`。

迁移脚本在 `migrations/versions/0001_create_events_and_signups.py`，升级与降级均已在 PostgreSQL 16.16 实跑通过。

## 十、已知边界与说明

1. 上游对接按工单要求先用接口桩推进：会员档案与 IAM 会话校验的真实字段名以上游实际返回为准，
   切换只需改环境变量，不改业务代码。
2. 满员判定用 `events.capacity` 与有效报名条数比较；`capacity` 为 0 表示不限人数，
   `allow_waitlist=true` 时满员不返回 `FULL`，改为放行并由报名提交接口处理候补队列。
3. 本接口只读，不写报名记录；预填内容以提交时的实际填写为准。
4. 活动配置超过 5 个自定义问题时按配置顺序截取前 5 个，多余部分丢弃并打警告日志，
   不做合并或改写，避免题面语义被曲解。
5. 判定顺序固定为「身份 → 已报名 → 截止 → 结束 → 满员」。身份判定前置是有意为之：
   未认证访客访问闭门会时固定返回 `NEED_AUTH`，不暴露该场活动是否已有他人报名。
6. 时间比较统一按 UTC 处理；库中存的是 naive 时间时按 UTC 解读。
7. 所有测试数据均为虚构（会员名统一带「测试」前缀，企业名统一带「虚构」前缀），
   档案里的手机号、邮箱、微信号是专门用于验证防泄漏的假值。
8. 投标阶段承诺的证据文件名为 `evidence/regression.txt` 与 `scripts/run_form_tests.sh`，
   实际交付改用 `docs/checks/unit.log` 与 `scripts/run_checks.py`（另有 `scripts/run_form_tests.ps1`），
   内容与承诺一致：真实命令、每条用例名、通过数与退出码。
