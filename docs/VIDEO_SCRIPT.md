# CW2 视频脚本（≤5 分钟，目标 4:40）

> 录制：Panopto Capture（Blackboard 里 Panopto 链接），露脸；分辨率 1080p；提前关掉无关窗口。
> 结构对应评分表：实现 35% / Azure 资源 35% / 高级特性 20% / 视频 10%。

## 0:00–0:20 开场（露脸 + 项目一句话）
- "Hi, I'm Bowen Lai, B01089110. This is ScoreVault — a cloud-native sheet music library where teachers upload scores and demo videos, and students browse and download them. Everything runs on Azure: Logic Apps for the REST API, Azure SQL for metadata, Blob Storage for files, plus Azure Functions and Translator as advanced features."
- 屏幕：Azure Portal → 资源组 `rg-scorevault-cw2`（展示资源清单）。

## 0:20–0:50 架构与资源（对应 Azure 35%）
- 打开资源组，逐一指认：
  - Storage account（scores / videos 容器 + $web 静态网站）
  - Azure SQL（dbo.scores）
  - 5 个 Logic Apps（raa/cia/ria/uia/dia + vup）
  - Function App（两个函数）
  - Translator
- 一句话："The static site calls Logic Apps over HTTPS; Logic Apps uses the SQL connector and the Blob connector; files never pass through the API as binary — the workflow writes them to Blob."

## 0:50–2:20 前端 CRUD 演示（对应实现 35%）
1. 打开静态网站 URL（`https://stscorevaultb01089110.z55.web.core.windows.net/`）。
2. **Create**：New score → 填标题/作曲家/乐器/难度/授权 → 选一个 PDF（或图片）+ 一个 MP4 → Save → 列表出现新行。
3. **Read**：点 👁 查看详情；回到列表。
4. **Update**：点 ✎ 改标题/难度 → Save → 列表刷新。
5. **Delete**：🗑 删除 → 列表减少。
6. 旁白："This is the CIA endpoint creating the row, the Blob connector writing the file, then a PATCH updating the row with the blob path."

## 2:20–3:10 后端证据（对应 Azure 35%）
- Logic Apps → scorevault-cia → Run history → 点开最近一次成功运行，展示 Insert_row / Create_blob / Update_row 三个动作。
- Azure SQL → Query editor（或已打开的查询结果）：`SELECT TOP 5 * FROM dbo.scores;` 展示行与 score_blob_path。
- Storage → scores 容器：展示 `2/moonlight.pdf`（或演示时上传的路径）。
- Postman/终端：对 `ria` URL 发 GET，展示 200 JSON（屏幕上能看到完整 URI）。

## 3:10–3:50 高级特性（对应 Advanced 20%）
- **Azure Functions**：`GET https://func-....azurewebsites.net/api/stats` → 返回 total / by_instrument / by_license；旁白："The function calls the RAA Logic App and aggregates the catalogue."
- **Azure AI Translator**：`POST /api/translate {"text":"Moonlight Sonata","to":"zh-Hans"}` → 返回中文译文；旁白："Metadata can be translated for international students."

## 3:50–4:30 CI/CD（对应 Azure 35% 里的 pipeline）
- 浏览器：GitHub 仓库 `Einswen/scorevault-cw2`（展示 frontend/pipeline）。
- Azure DevOps → Pipelines → 最近一次运行：绿色，显示 Node 20、Build static site、Publish artifact 步骤。
- 旁白："The pipeline triggers on every push to main, validates the front-end JavaScript and publishes the site artifact; deployment to the static website is wired in as the bonus step."

## 4:30–4:50 收尾（对应 Concluding 5%）
- 露脸："Two deviations from the CW1 design: the id is passed as a query parameter because Logic App consumption trigger URLs embed the signature, and files are written by the Logic Apps Blob connector instead of browser SAS upload. Both keep the same resource pattern and are easy to evolve."
- "Next steps: add Entra ID authentication, SAS-based direct upload, and CDN for global delivery."

## 录制前检查
- [ ] 前端能打开、CRUD 全过（先自测一遍）
- [ ] Logic App run history 有成功记录
- [ ] SQL 查询能看到数据
- [ ] Functions stats / translate 各调一次成功
- [ ] Azure DevOps pipeline 绿
- [ ] 时长 < 5:00，音画同步

## 补充（2026-12-14 之后的实际状态）

- 前端已加两个按钮：**Stats (Function)**（调用 `/api/stats`，显示按乐器/授权统计）和 **Translate description (AI Translator)**（把描述翻译成中文）。
- 列表里的文件名/▶ video 是可点击的 Blob SAS 链接。
- DELETE 现在会级联删除对应 Blob；PUT 会刷新 `updated_at`。
- 演示视频里展示最近一次绿色构建（构建 6/7，`fa111a6`），以及 Python v1 函数（`stats`、`translate`）。
- 与 CW1 设计的偏差：`/scores?id=` 用查询参数而非路径参数（Logic App 触发器签名约束）；媒体文件由 Logic Apps 的 Blob 连接器写入（而非浏览器 SAS 直传）；读取用容器级只读 SAS 链接。
