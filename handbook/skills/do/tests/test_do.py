from pathlib import Path
import importlib.util
import sys


SCRIPT_PATH = Path(__file__).parents[1] / "scripts" / "do.py"
SPEC = importlib.util.spec_from_file_location("do_script", SCRIPT_PATH)
assert SPEC is not None
do_script = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(do_script)
find_spec_by_name = do_script.find_spec_by_name
list_entries = do_script.list_entries
read_selected_entry = do_script.read_selected_entry


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_list_entries_only_includes_specs_sorted_by_filename(tmp_path: Path) -> None:
    write(tmp_path / "docs" / "superpowers" / "specs" / "2026-04-25-b.md", "# Spec B\n")
    write(tmp_path / "docs" / "superpowers" / "specs" / "2026-04-24-a.md", "# Spec A\n")
    write(tmp_path / "docs" / "superpowers" / "plans" / "2026-04-24-a.md", "# Plan A\n")

    entries = list_entries(tmp_path)

    assert [(index, title, path.name) for index, title, path in entries] == [
        (1, "Spec A", "2026-04-24-a.md"),
        (2, "Spec B", "2026-04-25-b.md"),
    ]


def test_read_selected_entry_returns_selected_spec(tmp_path: Path) -> None:
    write(tmp_path / "docs" / "superpowers" / "specs" / "2026-04-24-a.md", "# Spec A\n")
    write(tmp_path / "docs" / "superpowers" / "specs" / "2026-04-25-b.md", "# Spec B\n\nDo this.\n")

    path, content = read_selected_entry(tmp_path, 2)

    assert path.name == "2026-04-25-b.md"
    assert content == "# Spec B\n\nDo this.\n"


def test_read_selected_entry_rejects_unknown_number(tmp_path: Path) -> None:
    write(tmp_path / "docs" / "superpowers" / "specs" / "2026-04-24-a.md", "# Spec A\n")

    try:
        read_selected_entry(tmp_path, 2)
    except ValueError as error:
        assert str(error) == "未知编号：2"
    else:
        raise AssertionError("expected ValueError")


def test_find_spec_by_name_accepts_relative_spec_path(tmp_path: Path) -> None:
    path = tmp_path / "docs" / "superpowers" / "specs" / "2026-04-24-a.md"
    write(path, "# Spec A\n")

    matched_path, status = find_spec_by_name(
        tmp_path,
        "docs/superpowers/specs/2026-04-24-a.md",
    )

    assert status == 0
    assert matched_path == path


def test_find_spec_by_name_uses_global_indexes_for_multiple_matches(tmp_path: Path) -> None:
    write(tmp_path / "docs" / "superpowers" / "specs" / "2026-04-24-alpha.md", "# Alpha\n")
    write(tmp_path / "docs" / "superpowers" / "specs" / "2026-04-25-beta.md", "# Beta\n")
    write(tmp_path / "docs" / "superpowers" / "specs" / "2026-04-26-beta-extra.md", "# Beta Extra\n")

    matched_path, status = find_spec_by_name(tmp_path, "beta")

    assert status == 2
    assert matched_path is None


def test_main_prints_global_indexes_for_multiple_matches(
    tmp_path: Path,
    monkeypatch,
    capsys,
) -> None:
    write(tmp_path / "docs" / "superpowers" / "specs" / "2026-04-24-alpha.md", "# Alpha\n")
    write(tmp_path / "docs" / "superpowers" / "specs" / "2026-04-25-beta.md", "# Beta\n")
    write(tmp_path / "docs" / "superpowers" / "specs" / "2026-04-26-beta-extra.md", "# Beta Extra\n")

    monkeypatch.setattr(do_script, "project_root", lambda: tmp_path)
    monkeypatch.setattr(sys, "argv", ["do.py", "--spec", "beta"])

    exit_code = do_script.main()
    output = capsys.readouterr().out

    assert exit_code == 2
    assert "  2. Beta - 2026-04-25-beta.md" in output
    assert "  3. Beta Extra - 2026-04-26-beta-extra.md" in output
