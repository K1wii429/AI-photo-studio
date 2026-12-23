# 成员 D（刘卓然）开发与验收记录

对照《AI照相馆项目四人功能分工任务表》中刘卓然的 9 项功能（F28–F36，首期 5 项 + 扩展 4 项）逐项落地。
一句话概括：**订单 → 支付 → 制作 → 交付 → 售后** 全链路可运行，后台具备用户权限、模板内容、内容审核、运营统计与操作审计能力。

## 一、逐项交付与验收标准

| 编号 | 优先级 | 分工表完成标准 | 落地情况 |
|---|---|---|---|
| F28 订单管理 | 首期 | 创建并查看订单，记录商品、规格、金额、状态和交付信息 | 订单表新增 `order_no / item_name / spec / quantity / unit_price / contact / remark / delivery_path / delivered_at / download_count / last_download_at`；订单快照同时保存作品、生成路线与任务关键参数 |
| F29 在线支付 | 首期 | 提交支付并反馈结果；异常或待确认状态可以查询 | 每次支付尝试生成一条 `payments` 流水；状态 `created / pending / success / failed / unknown`；失败与待确认后订单仍为待支付可重试；提供流水列表与单条查询接口 |
| F30 电子照片交付 | 首期 | 支付完成后提供成片交付，并支持从订单历史中再次下载 | `GET /api/orders/{id}/delivery` 返回可交付状态与下载地址；`GET /api/orders/{id}/download` 从订单历史下载成片并累计 `download_count` |
| F31 用户与权限管理 | 首期 | 管理用户、工作人员和角色权限；不同角色只能执行授权操作 | `require_admin` / `require_staff` / `require_role`；用户列表分页筛选、角色调整、账号启停；停用后无法登录且已签发 token 立即失效 |
| F32 模板与内容管理 | 首期 | 支持新增、编辑、上架和下架模板及背景素材 | 新增 / 编辑 / 上下架 / 删除 / 封面上传；删除被任务引用的模板返回 409 提示改为下架 |
| F33 售后与内容审核 | 扩展 | 支持处理退款、重做、投诉，以及违规内容审核 | `after_sales` 工单：用户提交退款/重做/投诉，工作人员通过或驳回；退款通过 → 订单已退款，重做通过 → 订单回到制作中，驳回 → 回到售后前状态 |
| F34 违规内容审核 | 扩展 | 生成内容可标记违规并处理 | 作品新增 `review_status / review_note / reviewed_by / reviewed_at`；审核接口支持未送审/待审核/通过/驳回；投诉工单通过后自动把对应作品标记为待审核 |
| F35 运营统计 | 扩展 | 展示用户、订单和作品等统计信息 | `GET /api/admin/stats`：用户（角色/启停）、照片、任务、作品（分类/审核）、订单（状态/成交额/退款额）、支付、售后汇总 + 近 N 天订单量与成交额趋势 |
| F36 系统监控 | 扩展 | 记录关键操作和异常 | `audit_logs` 表 + `GET /api/admin/logs`（按操作/级别/操作人/对象过滤）；`GET /api/admin/monitor` 汇总失败任务、待确认支付、未结售后、超时未支付订单与近期告警 |

## 二、订单状态机（F28 的统一口径）

```
pending 待支付 ──支付成功──► paid 已支付 ──► producing 制作中 ──► delivered 已交付
   │                            │                │                    │
   └──取消──► cancelled          └────────────────┴────────────────────┘
                                              发起售后
                                                 ▼
                                    after_sale 售后中 ──退款──► refunded 已退款
                                                 └──驳回/完结──► 回到售后前状态
```

规则集中在 `backend/app/services/order_flow.py`，用户侧与后台侧共用同一张迁移表，越权跳步统一返回 400 并给出中文原因。
支付成功后可交付的状态集合 = `{paid, producing, delivered}`；可发起售后的状态集合 = 同一集合。

## 三、新增接口

### 用户侧（`backend/app/api/orders.py`）

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/orders` | F28 下单（商品、规格、数量、金额、联系信息、备注） |
| GET | `/api/orders?status=` | F28 我的订单列表 |
| GET | `/api/orders/{id}` | F28 详情（内嵌支付流水与售后工单，含 `can_pay/can_cancel/can_deliver/can_download/can_after_sale`） |
| POST | `/api/orders/{id}/cancel` | F28 待支付订单取消 |
| POST | `/api/orders/{id}/pay` | F29 提交支付，返回支付流水 |
| GET | `/api/orders/{id}/payments` | F29 该订单的全部支付尝试 |
| GET | `/api/payments?status=` | F29 支付记录查询（`status=unknown` 筛出待确认） |
| GET | `/api/payments/{id}` | F29 单条流水查询 |
| GET | `/api/orders/{id}/delivery` | F30 交付信息 |
| POST | `/api/orders/{id}/deliver` | F30 成片交付 |
| GET | `/api/orders/{id}/download` | F30 订单历史再次下载 |
| POST | `/api/orders/{id}/after-sales` | F33 提交售后 |
| GET | `/api/orders/{id}/after-sales` | F33 售后进展 |

### 后台侧（`backend/app/api/admin.py`）

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET / POST | `/api/admin/templates` | admin | F32 列表（含未上架）/ 新增 |
| PATCH | `/api/admin/templates/{id}` | admin | F32 编辑 |
| PATCH | `/api/admin/templates/{id}/toggle` | admin | F32 上架/下架 |
| DELETE | `/api/admin/templates/{id}` | admin | F32 删除（被任务引用时 409） |
| POST | `/api/admin/templates/{id}/image` | admin | F32 封面上传 |
| GET | `/api/admin/users` | admin | F31 分页 + 角色/状态/关键字筛选 |
| PATCH | `/api/admin/users/{id}` | admin | F31 角色调整 / 启停 / 资料 |
| GET | `/api/admin/orders` | staff | F28 后台订单列表 |
| POST | `/api/admin/orders/{id}/status` | staff | F28 推进状态（受状态机约束） |
| GET | `/api/admin/payments?needs_confirm=` | staff | F29 对账列表 |
| POST | `/api/admin/payments/{id}/confirm` | staff | F29 人工确认待确认流水 |
| GET | `/api/admin/after-sales` | staff | F33 售后工单队列 |
| PATCH | `/api/admin/after-sales/{id}` | staff | F33 处理工单 |
| GET | `/api/admin/works` | staff | F34 内容审核列表 |
| PATCH | `/api/admin/works/{id}/review` | staff | F34 打审核标记 |
| GET | `/api/admin/stats` | admin | F35 运营统计 |
| GET | `/api/admin/logs` | admin | F36 审计日志 |
| GET | `/api/admin/monitor` | admin | F36 异常监控 |

## 四、权限矩阵（F31）

| 能力 | user | staff | admin |
|---|---|---|---|
| 自己的订单/支付/交付/售后 | ✅ | ✅ | ✅ |
| 订单制作交付、支付对账、售后处理、内容审核 | ❌ | ✅ | ✅ |
| 用户角色与账号启停 | ❌ | ❌ | ✅ |
| 模板与背景素材管理 | ❌ | ❌ | ✅ |
| 运营统计与审计日志 | ❌ | ❌ | ✅ |

约束：管理员不能修改自己的角色、不能停用自己；系统始终保留至少一个启用状态的管理员；被停用账号登录返回 403，旧 token 也会被 `get_current_user` 拒绝。

## 五、数据表与迁移

新增三张表：`payments`（支付流水）、`after_sales`（售后工单）、`audit_logs`（操作审计）。
`orders / works / templates / users` 通过 `backend/app/core/migrations.py` 的 `migrate_member_d()` 增量补列，
启动入口 `migrate_schema()` 会先跑原有作品迁移再跑成员D 迁移，**可重复执行、不删除既有数据**。

## 六、前端页面

| 页面 | 覆盖 | 说明 |
|---|---|---|
| `pages/user/OrdersPage.vue` | F28 | 展示订单号、商品、规格、数量、下载次数与全部订单状态 |
| `pages/user/OrderDetailPage.vue` | F28–F30、F33 | 模拟支付（可演示成功/失败/待确认）、交付、再次下载、取消订单、提交售后；展示支付流水与售后记录 |
| `pages/management/AdminPage.vue` + 7 个分区组件 | F31–F36 | 工作概览、用户管理、风格模板、订单管理、内容审核、数据统计、操作日志——**全部为真实接口数据，管理端已无示例数据** |
| `pages/management/StaffWorkbench.vue`（`/staff`） | F28/F29/F33/F34 | 工作人员工作台：订单制作队列、支付对账、售后工单、内容审核 |

## 七、本地验收方式

```bash
cd backend
ruff check app
pytest -q tests/test_student4.py

cd ../frontend
npm test && npm run build
```

手工验收路径：

1. 注册两个账号，用第一个账号把第二个提升为 `staff`（后台 → 用户管理），再注册一个普通用户；
2. 普通用户在作品页下单 → 订单详情里用「模拟支付」分别试 `成功 / 失败 / 待确认`，确认失败与待确认后订单仍可重新支付；
3. `staff` 登录 `/staff`：把支付流水「确认收款」→ 订单变已支付 → 「开始制作」→「交付成片」；
4. 用户在订单详情「下载高清作品」，刷新后 `已下载 N 次` 递增（订单历史可反复下载）；
5. 用户提交「退款」售后 → 订单变售后中 → `staff` 在售后工单里通过 → 订单变已退款；
6. 管理员在「数据统计」核对成交金额与订单状态分布，「操作日志」核对上述每一步都留痕。

## 八、测试覆盖

`backend/tests/test_student4.py`（均为真实接口调用，无 mock）：

- F28：商品/规格/金额记录、按状态筛选、用户隔离、非法状态迁移被拒、合法状态推进；
- F29：失败与待确认可查询后重试成功、已支付不可重复支付、沙箱通道预留返回 503、后台对账确认；
- F30：支付前不可交付/下载、交付后可反复下载并计数；
- F31：三角色权限矩阵、角色调整、停用后登录与旧 token 失效、管理员自我保护；
- F32：新增/编辑/上下架/删除、被引用模板不可删除、封面素材随上下架对用户端可见性变化、非图片被拒；
- F33：退款/重做/驳回三条分支对订单状态的正确回滚、重复工单被拒、驳回必须写说明；
- F34：审核标记与驳回必填原因、投诉通过后自动标记待审核；
- F35：统计口径与趋势、已取消订单不计入成交额；
- F36：审计日志按操作/级别/操作人过滤、监控汇总异常；
- 迁移：老库补列可重复执行且不破坏既有数据。

## 九、模拟方式说明（务必写入验收材料）

- **支付**：首期使用 `channel=mock` 的**模拟支付**，不接真实资金通道，不会扣款。请求体 `outcome` 可指定 `success / failed / unknown` 三种结果，用于演示"异常或待确认状态可以查询"这一验收点。
- **支付宝沙箱**：通道已在接口层预留（`channel=alipay_sandbox` 返回 503 并说明未配置商户参数）。接入时只需在 `api/orders.py` 的支付分支创建预下单、跳转并由异步回调调 `apply_transition`，订单与交付链路无需改动。
- **定价**：订单金额按 `services/order_flow.py` 的价格表（类别基础价 + 证件规格加价）计算；前端或调用方显式传入的金额会覆盖默认值。生成内容的人工质检为演示流程。

## 十、协作接口变化（请 A/B/C 注意）

1. `POST /api/orders/{id}/pay` 的响应由 `OrderOut` 改为 **`PaymentOut`**（支付流水）。原先只读 `status` 的调用方需改为读支付流水状态，或直接读 `GET /api/orders/{id}`。
2. `GET /api/admin/users` 由数组改为**分页对象** `{total, page, page_size, items}`（`UserManagement.vue` 已同步）。
3. `POST /api/orders` 请求体兼容旧调用：仍接受 `{work_id, amount}`；`amount` 传 0 或缺省时按价格表计价，避免出现无法支付的零元订单。
4. `User` 新增 `active` 字段：登录接口现在会在账号停用时返回 403。
5. `Work` 新增审核字段，作品创建流程不受影响（默认 `review_status="none"`）。

## 十一、未完成与限制

- 支付宝沙箱未真实接入（无商户参数），仅预留通道，验收按上述"模拟方式"口径。
- 支付回调验签、退款到账、对账文件下载等第三方能力未实现。
- 统计为实时聚合查询，未做物化视图/缓存；数据量上万后需要加索引或定时汇总。
- 审计日志只写不归档，暂无导出与保留期策略。
- 后台列表除用户/支付/售后/审核外未做分页（订单列表按 `limit` 截断），大面积数据接入前需补齐。
