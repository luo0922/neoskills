from pathlib import Path


SKILL_PATH = Path(__file__).parents[1] / "SKILL.md"


def read_skill() -> str:
    return SKILL_PATH.read_text(encoding="utf-8")


def test_discuss_requires_context_before_writing_spec() -> None:
    skill = read_skill()

    assert "读代码、读原则文档、读与本次任务相关的文件" in skill
    assert "业务判断、产品取舍、架构决策" in skill
    assert "问时给出推荐方案和默认处理方式" in skill


def test_discuss_requires_checklist_before_writing_spec() -> None:
    skill = read_skill()

    assert "讨论检查清单" in skill
    assert "目标与范围" in skill
    assert "文件归属" in skill
    assert "验证方式" in skill


def test_discuss_appends_do_handoff_without_replacing_superpowers_spec() -> None:
    skill = read_skill()

    assert "Superpowers design spec" in skill
    assert "Do Handoff" in skill
    assert "任务类型" in skill
    assert "允许修改范围" in skill
    assert "停止条件" in skill
