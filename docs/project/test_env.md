# 服务器配置文档

本文档记录系统所涉及的所有服务器、平台服务的访问信息。

> **安全提示**：本文档包含敏感凭证信息，请勿提交到 Git 仓库或公开分享。
> 已通过 `.gitignore` 保护。

---

## 1. Supabase

### 1.1 Supabase 项目概览

| 项目名称 | 项目引用名 | 托管平台 | 环境 |
|---------|-----------|---------|------|
| neolyst | neolyst-test | Zeabur | 测试 |

### 1.2 Zeabur Supabase 管理后台

| 项目 | 值 |
|------|---|
| 管理后台 URL | https://neolyst-test.zeabur.app |
| 管理员用户名 | neolyst-test |
| 管理员密码 | Du1bO3wztRdiy895nYgr7H4j6c0sB2Ul |

### 1.3 Supabase 数据库

| 项目 | 值 |
|------|---|
| 数据库 Host | 47.239.121.31 |
| 数据库 Port | 32427 |
| 数据库用户名 | supabase_admin |
| 数据库密码 | ch2MmNaEIbe3l60q95H7v8Gdo4xSU1yW |
| 数据库名称 | postgres |
| 连接字符串（pg） | `postgresql://supabase_admin:ch2MmNaEIbe3l60q95H7v8Gdo4xSU1yW@47.239.121.31:32427/postgres` |

### 1.4 Supabase API

| 项目 | 值 |
|------|---|
| Project Ref ID | project-69df53d283f86d57bd3e0830 |
| anon / public key（`SUPABASE_ANON_KEY`） | `eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyAgCiAgICAicm9sZSI6ICJhbm9uIiwKICAgICJpc3MiOiAic3VwYWJhc2UtZGVtbyIsCiAgICAiaWF0IjogMTY0MTc2OTIwMCwKICAgICJleHAiOiAxNzk5NTM1NjAwCn0.dc_X5iR_VP_qT0zsiyj_I_OZ2T9FtRU2BBNWN8Bu4GE` |
| service_role / secret key（`SUPABASE_SERVICE_KEY`） | `eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyAgCiAgICAicm9sZSI6ICJzZXJ2aWNlX3JvbGUiLAogICAgImlzcyI6ICJzdXBhYmFzZS1kZW1vIiwKICAgICJpYXQiOiAxNjQxNzY5MjAwLAogICAgImV4cCI6IDE3OTk1MzU2MDAKfQ.DaYlNEoUrrEn2Ig7tqibS-PHK5vgusbcbo7X36XVt4Q` |

### 1.5 Supabase Storage（待补充）

| 项目 | 值 |
|------|---|
| Storage Bucket 名称 | |
| Storage Public URL | |

### 1.6 认证配置（待补充）

| 项目 | 值 |
|------|---|
| SMTP 发送邮箱 | |
| SMTP 用户名 | |
| SMTP 密码 | |
| SMTP Host | |
| SMTP Port | |

---

## 2. Hermes（阿里云部署服务）

> Hermes 是一个部署在阿里云的服务，提供 AI 模型调用能力。

### 2.1 服务器连接

| 项目 | 值 |
|------|------|
| 服务器 IP | 47.76.199.172 |
| SSH 端口 | 22 |
| SSH 用户名 | root |
| SSH 密码 | Shk8s@123 |
| 登录命令 | `ssh root@47.76.199.172` |

### 2.2 服务状态

| 服务 | 状态 | 端口 | 说明 |
|------|------|------|------|
| hermes-webui | 运行中 | 8787 | Web UI 界面 |

### 2.3 Web UI

| 项目 | 值 |
|------|---|
| Web UI 访问地址 | http://neospace-test.opendeip.ai/ |
| 管理员用户名 | Hermes |
| 管理员密码 | Passw0rd |

### 2.4 大模型配置

| 项目 | 值 |
|------|---|
| 默认模型名称 | kimi-k2.6 |
| 模型 Provider | kimi-coding |
| 模型 API Base URL | https://api.kimi.com/coding |
| 模型 API Key | `sk-kimi-Lwi8StTMZJddcW0so1GZF5CM1h4reyNHDLlyCyg178fWKTwtgun6aULVZYlCBezj` |

---

## 3. neolyst Web 应用

| 项目 | 值 |
|------|---|
| Web 访问地址 | http://neolyst-test.opendeip.ai/ |
| 管理员用户名 | yangxue@opendelp.com |
| 管理员密码 | Admin123 |

---

## 4. 其他服务

### 4.1 GitHub 部署账号

| 项目 | 值 |
|------|---|
| 账号邮箱 | tongren2026@proton.me |
| 密码 | Shk8s@123 |

<!-- 待补充 -->

---

## 更新记录

| 日期 | 更新内容 | 更新人 |
|------|----------|--------|
| 2026-04-26 | 创建文档，填充 Supabase / Hermes 信息 | |
