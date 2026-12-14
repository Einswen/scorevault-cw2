# CW2 施工计划（评分表倒推版）

> 课程：COM682 Cloud Native Development · CW2 — 实现、部署、测试 CW1 设计
> 截止：2027-01-06（周三）英国时间 12:00 = 北京时间 20:00｜可提交 3 次｜单文件 ≤200MB
> 交付物：**≤5 分钟视频**（唯一提交物），展示运行中的应用 + Azure 资源 + CI/CD + 高级特性

## 0. 评分表 → 视频证据映射（先写这张表，再写代码）

| 评分项 | 权重 | 70–79 关键描述 | 80+ 关键描述 | 视频里必须出现 |
|---|---:|---|---|---|
| 实现 | 35% | 全部组件集成、连贯可用 | 达到"可教学"水准、创新 | 前端 CRUD 全流程 + 与后端/存储的联动 |
| Azure 资源 | 35% | 全部正确部署、集成、交互 | 组合关系清晰、可迁移 | Blob / SQL / Logic Apps / CI/CD 的资源页与 URI |
| 高级特性 | 20% | 多个特性良好集成 | 专家级集成、显著增值 | ≥2 个特性：点名 + 现场演示 |
| 视频 | 10% | 专业、结构清晰、<5 分钟 | 出版级、可教学 | 叙事完整、时间合规、露脸 |

**硬性 5 件套**（缺一掉档）：可跑前端 → REST CRUD 五项；Blob 存文件；Azure SQL（或 Cosmos）存元数据；Logic Apps 托管 API；Azure DevOps + GitHub CI/CD；≥2 高级特性（Functions / QnA / Translator）。

## 1. 技术方案（沿用 CW1 的 ScoreVault 设计）

```
前端（Storage 静态网站 $web）
  │ fetch
  ▼
Logic Apps（Consumption，5 个 HTTP 触发工作流）
  ├─ RAA  GET    /scores          列表（分页/筛选）
  ├─ CIA  POST   /scores          创建（返回 SAS 上传地址）
  ├─ RIA  GET    /scores/{id}     单条
  ├─ UIA  PUT    /scores/{id}     更新
  └─ DIA  DELETE /scores/{id}     删除（级联清理 Blob）
  │ SQL 连接器                │ Blob 连接器
  ▼                           ▼
Azure SQL（scores / media_assets...）   Blob（scores / videos）
  
高级特性：
  ① Azure Functions（Python，HTTP 触发）：/api/stats 统计聚合（或 /api/health）
  ② Azure AI Translator：曲谱标题/描述中英互译
CI/CD：
  GitHub repo → Azure DevOps Pipeline → build 前端 → 部署到 $web（基线 build 必做，部署为加分）
```

## 2. 里程碑（按 23 天倒排）

| 阶段 | 内容 | 产出 |
|---|---|---|
| D1–D2 | 订阅确认、资源命名、RG 建立；SQL schema 落库 | 可登录的 az 会话、schema.sql |
| D3–D5 | Blob 容器 + 静态网站；前端 SPA 完成 CRUD（接 mock） | 前端可本地跑 |
| D6–D9 | Logic Apps 5 个工作流 + 连接器；用 Postman/curl 逐个验证 | 5 个端点返回正确 |
| D10–D11 | 前端对接真实 API；上传/下载打通 SAS | 端到端可用 |
| D12–D13 | 高级特性 ① Functions（Python） | 函数可调用 |
| D14–D15 | 高级特性 ② Translator | 翻译接口可用 |
| D16–D17 | GitHub 仓库 + Azure DevOps Pipeline（build 成功；部署加分） | 流水线绿 |
| D18–D19 | 全链路回归 + 录屏彩排 | 测试记录 |
| D20–D21 | 视频脚本 + 录制（≤5 分钟，露脸） | MP4 |
| D22 | 上传 Blackboard（第 1 次提交），检查回放 | 提交记录 |
| D23 | 缓冲/重录（最多 3 次提交） | 最终提交 |

## 3. 每步验收（避免"结构完整=能拿分"）

- 每个 Logic App 端点：Postman 200/201/404 都验证，视频里展示成功与失败各一条；
- 每个 Azure 资源：在视频里打开资源页，展示名字与用途，再指到 URI；
- 高级特性：视频中**点名 + 演示输入输出**，不能只说"用了"；
- 视频时长：4:30–4:50，留余量；分镜先写后录；
- 提交前：本机播放 MP4 核对时长/音画；Blackboard 上传后回放确认。

## 4. 当前进度

- [x] CW2 要求与评分表已核对（`COM682_CW2_要求/`）
- [ ] Azure 订阅确认 + az login
- [ ] 资源组与命名
- [ ] SQL schema
- [ ] 前端
- [ ] Logic Apps
- [ ] Functions / Translator
- [ ] CI/CD
- [ ] 视频
