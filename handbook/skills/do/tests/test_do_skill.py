from pathlib import Path


SKILL_PATH = Path(__file__).parents[1] / "SKILL.md"


def read_skill() -> str:
    return SKILL_PATH.read_text(encoding="utf-8")


def stop_condition_bullets() -> list[str]:
    skill = read_skill()
    section = skill.split("## 停止规则", 1)[1].split("阻塞报告必须包含：", 1)[0]
    return [line.removeprefix("- ").strip() for line in section.splitlines() if line.startswith("- ")]


def execution_section() -> str:
    skill = read_skill()
    return skill.split("## 执行流程", 1)[1].split("## 停止规则", 1)[0]


def test_skill_uses_simple_section_structure() -> None:
    skill = read_skill()

    assert "## 入口" in skill
    assert "## 执行流程" in skill
    assert "## 停止规则" in skill
    assert "agent 负责读取 spec" not in skill
    assert "`scripts/do.py` 只列出" not in skill
    assert "## Agent 与脚本分工" not in skill
    assert "## 启动" not in skill
    assert "## 默认行为" not in skill
    assert "## 默认执行契约" not in skill
    assert "## 自动执行流程" not in skill
    assert "## Worktree 默认" not in skill


def test_execution_flow_contains_defaults_in_ordered_steps() -> None:
    section = execution_section()

    assert section.strip().startswith("1. ")
    assert "默认使用 Superpowers 推荐路径" in section
    assert "默认使用 `superpowers:subagent-driven-development`" in section
    assert "不要自动 merge、push、创建 PR 或 discard" in section


def test_block_report_requires_plain_language_before_rule_citation() -> None:
    skill = read_skill()

    assert "简短结论" in skill
    assert "为什么停下来" in skill
    assert "先用人能看懂的话说明为什么不能继续" in skill
    assert "对应停止条件" in skill


def test_stop_conditions_only_include_confirmed_hard_stops() -> None:
    assert stop_condition_bullets() == [
        "需要用户凭据、生产权限或外部系统权限。",
        "基线测试失败。",
        "implementation plan 暴露 spec 缺口。",
        "代码审查发现 Critical 或 Important 问题，且修复会改变 spec 边界。",
        "需要 merge、push、创建 PR 或 discard，但用户没有明确要求。",
    ]
