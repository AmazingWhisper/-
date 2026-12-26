# 基于大模型 API 的投诉建议智能工单管理系统

面向高校本科毕业设计的轻量化 AI 投诉建议工单管理系统。采用前后端分离架构，支持通过标准 OpenAI 兼容接口调用第三方大模型（如 DeepSeek、通义千问、智谱、OpenAI 等）对投诉建议文本进行自动分类、情感判断、优先级评估、摘要提取、回复建议生成与阶段性归纳汇总；在未配置密钥或接口异常时自动降级为规则引擎分析，保证系统开箱即用。

## 目录结构

```text
.
├── backend/                          # Python Flask + SQLAlchemy + SQLite 后端
│   ├── app/
│   │   ├── models.py                 # 数据模型（User / Ticket / TicketLog / SummaryReport / SystemSetting）
│   │   ├── auth.py                   # 登录、注册、Bearer Token 鉴权
│   │   ├── seed.py                   # 幂等初始化演示账号与示例工单
│   │   ├── routes/                   # RESTful API 路由
│   │   └── services/                 # 大模型 API 服务、规则降级引擎、工单流转逻辑
│   ├── tests/test_api.py             # pytest 接口与业务流程测试
│   ├── API_CONTRACT.md               # 前后端接口约定
│   ├── requirements.txt              # Python 依赖
│   └── run.py                        # 后端启动入口
├── frontend/                         # Vue 3 + Vite + Element Plus + ECharts 前端
│   └── src/
│       ├── api/                      # Axios 封装与模块 API
│       ├── layouts/                  # 后台主布局
│       ├── router/                   # 路由与角色守卫
│       ├── stores/                   # 登录态管理
│       └── views/                    # 登录、看板、录入、工单列表、详情流转、报告、设置、用户管理
├── 表2-任务书.docx                   # 四川大学本科毕业论文（设计）任务书
└── 表3-开题报告（包含会议纪要）.docx  # 本科毕业论文（设计）开题报告（第3页会议纪要留空）
```

## 技术栈

- **后端**：Python 3.13、Flask、Flask-SQLAlchemy、Flask-CORS、SQLite（可通过 `DATABASE_URL` 切换 MySQL）
- **前端**：Vue 3（Composition API）、Vite、Element Plus、ECharts、Axios、Vue Router 4
- **AI 能力**：OpenAI 兼容 `/chat/completions` 接口 + 确定性规则降级兜底

## 快速启动

### 方式一：一键启动（推荐，Windows）

双击仓库根目录的 `start.bat`，脚本会自动构建前端静态资源（如未构建）、启动 Flask 服务（同时托管前端页面与 `/api` 接口），并打开 `http://127.0.0.1:5000`。

### 方式二：前后端分离开发启动

### 1. 启动后端

```bash
cd backend
pip install -r requirements.txt
python run.py
```

默认监听 `http://127.0.0.1:5000`，首次启动会自动建表并写入演示账号与示例工单。

运行后端测试：

```bash
cd backend
python -m pytest -q
```

### 2. 启动前端

```bash
cd frontend
npm install
npm run dev
```

Vite 开发服务器已配置 `/api` 代理到 `http://127.0.0.1:5000`。

生产构建：

```bash
cd frontend
npm run build
```

## 演示账号

| 角色 | 账号 | 密码 | 说明 |
| --- | --- | --- | --- |
| 管理员 | `admin` | `admin123` | 全部功能、用户管理、大模型 API 配置 |
| 处理人 | `handler1` | `handler123` | 客服专员（张敏），工单处理与汇总报告 |
| 处理人 | `handler2` | `handler123` | 技术支持（李强），工单处理与汇总报告 |
| 普通用户 | `user1` | `user123` | 投诉建议录入、查看本人工单与统计 |

## 配置第三方大模型 API

管理员登录后进入左侧菜单「大模型设置」，填写任意 OpenAI 兼容服务参数即可：

- **Base URL**：例如 `https://api.deepseek.com/v1` 或其他兼容接口地址
- **Model**：对应平台模型名称
- **API Key**：后端脱敏保存与回显
- 点击「测试连接」验证连通性，启用开关后新建工单与报告生成即调用大模型 API（分析来源显示为 `llm`，否则自动降级为 `fallback`）。
