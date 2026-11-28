# 岩土工程勘察数据管理系统

岩土工程师、钻探技师和试验员共同管理勘察钻孔数据，记录岩土样品试验结果，核验地层分层后按勘察规范编制报告。

这是一个前后端分离的管理平台：前端 Vue 3 + Vite + TypeScript，后端 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/routers/sample_receipt.py  样品领取单与试验核销专用接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/sample_receipt.py  样品领取/封条核对/实物核销规则
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 项目登记 | `project_register` | 勘察项目 | 项目编号、项目名称、工程地点 |
| 钻孔记录 | `borehole_record` | 钻孔档案 | 钻孔编号、所属项目、钻孔深度 |
| 地层划分 | `stratum_layer` | 地层记录 | 所属钻孔、层序编号、层底深度 |
| 土样采集 | `soil_sample` | 土样档案 | 样品编号、取样钻孔、取样深度 |
| 室内试验 | `lab_test` | 试验记录 | 试验编号、样品编号、试验项目 |
| 原位测试 | `in_situ_test` | 测试记录 | 测试编号、测试钻孔、测试类型 |
| 岩样鉴定 | `rock_sample` | 岩样档案 | 岩样编号、取样钻孔、岩石名称 |
| 水文观测 | `groundwater_obs` | 水文记录 | 钻孔编号、初见水位、稳定水位 |
| 钻探日志 | `drilling_log` | 钻探记录 | 钻孔编号、钻进回次、进尺深度 |
| 测绘布点 | `survey_point` | 测点档案 | 测点编号、所属项目、坐标X |
| 剖面图编绘 | `profile_section` | 剖面资料 | 剖面编号、所属项目、剖面起点 |
| 承载力分析 | `bearing_capacity` | 分析结果 | 分析对象、持力层深度、承载力特征值 |
| 物探测试 | `seismic_survey` | 物探数据 | 测线编号、测试方法、测线长度 |
| 参数统计 | `parameter_stat` | 统计成果 | 统计范围、参数名称、样本数量 |
| 勘察报告 | `survey_report` | 报告编制 | 报告编号、所属项目、报告章节 |
| 质量审查 | `quality_check` | 审查记录 | 审查对象、审查类型、审查标准 |
| 仪器标定 | `equipment_calib` | 标定记录 | 仪器名称、仪器编号、标定日期 |
| 数据归档 | `data_archive` | 归档档案 | 归档对象、归档类型、数据量 |

## 样品领取（整箱土样逐件核对）

整箱土样到样后，试验员在「样品领取」页按**项目 + 交接箱**打开领取单，逐件扫录封条
登记实际收到的样品。该能力是 `soil_sample → lab_test` 之间的领域子流程，使用独立的
交接箱/领取台账（`handover_box`、`handover_item`、`sample_receipt`、
`sample_receipt_line`），不计入 18 个标准业务模块。

接口（前缀 `/api/sample-receipt`）：

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/boxes?project_id=&keyword=` | 按项目和交接箱查看领取单与领取进度 |
| GET | `/boxes/{交接箱编号}` | 逐件核对结果，并从已领土样追溯到消耗它的试验单 |
| POST | `/submit` | 提交本次领取（可多件，逐件带扫录封条号与领取结果） |
| POST | `/lab-test/register` | 室内试验登记，核销实物件号并返回试验记录编号 |

业务规则（集中在 `app/services/sample_receipt.py`，写操作由同一把锁串行化）：

- 扫录封条与送检记录一致、且样品已送检才能登记「已领取」；冲突只能列「差异件」，
  跳级登记为已领取一律拒绝。
- 另一工程（所属项目不同）的封条不能用于本箱，按硬错误拒绝。
- 同名样品须核对送检项目与钻孔，扫录样品编号与送检记录不一致即拒绝。
- 尚未送检的样品只能列为差异件。
- 每件实物只生效一笔领用，重复/并发提交只保留一笔；差异件补齐正确封条后旧记录作废、
  新领取生效。
- 同箱存在未解决的封条差异时，不能生成被核销的试验单；核销后可在交接箱查询中
  从土样反查到实际消耗它的试验单，且同一件不会被重复核销。

## 约定

- 全部模块共享前端工作台和一套资源路由。各模块的业务规则位于 `backend/app/services/`。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。
