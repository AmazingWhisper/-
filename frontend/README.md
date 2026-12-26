# 基于大模型 API 的投诉建议智能工单管理系统

## 环境要求

- Node.js 18 或更高版本
- npm
- 可访问的后端服务（本地开发默认监听 `http://127.0.0.1:5000`）

## 安装与启动

```sh
npm install
npm run dev
```

Vite 自动将 `/api` 请求转发到 `http://127.0.0.1:5000`。请启动后端后登录，演示账号为 `admin/admin123`、`handler1/handler123`、`user1/user123`。

## 验证

```sh
npm test
npm run build
```

生产构建生成到 `dist/`。

## 页面访问权限

管理员可访问全部功能；处理员可访问看板、报告、录入和工单；普通用户可录入和查询工单。最终数据权限由后端接口校验。