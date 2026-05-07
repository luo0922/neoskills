# neoskills

AI 驱动的分析师投研报告平台。以 Skill 为载体封装业务流程，通过渐进式自动化将人工从操作者提升为监督者。

## 目录

| 目录 | 用途 |
|------|------|
| `docs/` | 项目文档、通用原则、设计记录。入口见 [docs/README.md](./docs/README.md)。 |
| `handbook/` | 跨项目复用的 `discuss` / `do` 工作手册。详见 [handbook/README.md](./handbook/README.md)。 |
| `reports/` | 研报原始文件与处理中的工作副本，按报告分目录存放。 |
| `samples/` | 示例输入、样本文档和调试素材。 |
| `skills/` | 项目专用 skills（neolyst、report_generator、word2pdf 等），含脚本、测试和说明。 |
| `supabase/` | Supabase 配置、迁移和本地数据库文件。详见 [docs/principles/DEV_SUPABASE.md](./docs/principles/DEV_SUPABASE.md)。 |
| `templates/` | 研报生成和 skill 流程使用的模板，按模板类型分目录。 |

## 文档指引

- 首次了解项目 → [docs/project/overview.md](./docs/project/overview.md)


## 安装 skills

### 项目 skills

根目录 `skills/` 存放 neoskills 项目专用 skills。开发或测试时，可把每个 skill 用目录链接安装到用户级 skills 目录（会替换已有同名 skill）。

**Codex**

```powershell
$target = if ($env:CODEX_HOME) { Join-Path $env:CODEX_HOME "skills" } else { Join-Path $HOME ".codex\skills" }
New-Item -ItemType Directory -Force $target | Out-Null
Get-ChildItem -Directory .\skills | ForEach-Object {
    $dst = Join-Path $target $_.Name
    if (Test-Path $dst) { Remove-Item -LiteralPath $dst -Recurse -Force }
    New-Item -ItemType Junction -Path $dst -Target $_.FullName | Out-Null
}
```

**Claude Code**

```powershell
$target = Join-Path $HOME ".claude\skills"
New-Item -ItemType Directory -Force $target | Out-Null
Get-ChildItem -Directory .\skills | ForEach-Object {
    $dst = Join-Path $target $_.Name
    if (Test-Path $dst) { Remove-Item -LiteralPath $dst -Recurse -Force }
    New-Item -ItemType Junction -Path $dst -Target $_.FullName | Out-Null
}
```

### 工作手册 skills

`handbook/skills/` 下的 `discuss` 和 `do` 是跨项目工作方式，建议安装到用户级 skills 目录。安装命令见 [handbook/README.md](./handbook/README.md)。


