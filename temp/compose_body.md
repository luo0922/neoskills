  1. 修改本地 schema 规范和 company schema

  改：

  - docs/project/template_schema.md
  - templates/company/zh/schema.yaml
  - templates/company/en/schema.yaml

  加入：

  fragment_mode: block

  或：

  fragment_mode: page

  ---
  2. 上传 Neolyst 模板和 schema

  把 company 中英文模板和 schema 先发布到 Neolyst。

  这一步执行前需要确认，因为它会改远端状态。

  命令大致是：

  uv run python scripts/cli.py template-upsert \
    --report-type company \
    --language zh \
    --template-path templates/company/zh/template.docx \
    --schema-path templates/company/zh/schema.yaml

  uv run python scripts/cli.py template-upsert \
    --report-type company \
    --language en \
    --template-path templates/company/en/template.docx \
    --schema-path templates/company/en/schema.yaml

  实际模板路径要先确认。

  ---
  3. 修改 report_composer

  让 composer 读取 fragment_mode，并按：

  - block
  - page

  分流到整块导入逻辑。

  ---
  4. 修改 report_extractor

  让 extractor 按 fragment_mode 判断切片要求：

  - block：摘要类，不要求整页
  - page：正文类，要求页级结构保真

  不要再按字段名 body 写死。

  ---
  5. 检查 report_generator

  确认：

  - 拆 schema 时不丢 fragment_mode
  - 写 report_schema.yaml 时保留 fragment_mode
  - 调 composer 时传入的 schema 保留 fragment_mode

  ---
  6. 修改 skill 和项目文档

  包括：

  - docs/project/skill_report_composer.md
  - docs/project/skill_report_extractor.md
  - docs/project/skill_report_generator.md
  - skills/report_composer/SKILL.md
  - skills/report_extractor/SKILL.md

  ---
  7. 补测试和跑端到端

  至少验证：

  - block/page schema 解析正确
  - 摘要 block 可插入在标签下方
  - body page 整块导入
  - chart 不丢
  - fragment 页眉页脚不带入
  - 页面框架跟模板
  - generator 全链路不丢 fragment_mode