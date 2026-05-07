from __future__ import annotations

import argparse
from pathlib import Path


SPECS_DIR = Path("docs") / "superpowers" / "specs"


def project_root() -> Path:
    return Path(__file__).resolve().parents[4]


def read_title(path: Path) -> str:
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return path.stem


def list_entries(root: Path) -> list[tuple[int, str, Path]]:
    specs_dir = root / SPECS_DIR
    paths = sorted(path for path in specs_dir.glob("*.md") if path.is_file())
    return [(index, read_title(path), path) for index, path in enumerate(paths, start=1)]


def resolve_spec_path(root: Path, spec: str) -> Path | None:
    raw_path = Path(spec)
    candidates = [raw_path, root / raw_path]
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    return None


def read_selected_entry(root: Path, selection: int) -> tuple[Path, str]:
    entries = list_entries(root)
    for index, _title, path in entries:
        if index == selection:
            return path, path.read_text(encoding="utf-8")
    raise ValueError(f"未知编号：{selection}")


def print_entries(root: Path) -> None:
    entries = list_entries(root)
    if not entries:
        print("没有可执行 spec：docs/superpowers/specs/*.md")
        return

    print("可执行 spec：")
    for index, title, path in entries:
        print(f"{index}. {title} - {path.relative_to(root).as_posix()}")
    print()
    print("回复数字即可选择 spec。")


def find_spec_by_name(root: Path, name: str) -> tuple[Path, int] | None:
    """返回 (path, 0) 或 (None, 1) 未找到 或 (None, 2) 多匹配。"""
    resolved_path = resolve_spec_path(root, name)
    if resolved_path is not None:
        return resolved_path, 0

    specs_dir = root / SPECS_DIR
    if not specs_dir.exists():
        return None, 1
    candidates = list(specs_dir.glob(f"*{name}*.md"))
    if not candidates:
        return None, 1
    if len(candidates) == 1:
        return candidates[0], 0
    exact = [p for p in candidates if p.stem == name or p.name == name]
    if len(exact) == 1:
        return exact[0], 0

    entry_indexes = {path: index for index, _title, path in list_entries(root)}
    print(f"多个匹配（{len(candidates)} 个），使用 --select 编号选择：")
    for path in candidates:
        title = read_title(path)
        print(f"  {entry_indexes[path]}. {title} - {path.name}")
    return None, 2


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--select", type=int, help="读取指定编号的 spec")
    parser.add_argument("--spec", type=str, help="spec 文件名或路径")
    args = parser.parse_args()

    root = project_root()
    if args.select is None and args.spec is None:
        print_entries(root)
        return 0

    if args.spec is not None:
        path, status = find_spec_by_name(root, args.spec)
        if status == 1:
            print(f"未找到 spec：{args.spec}")
            return 1
        if status == 2:
            return 2
        content = path.read_text(encoding="utf-8")
    elif args.select is not None:
        try:
            path, content = read_selected_entry(root, args.select)
        except ValueError as error:
            print(str(error))
            return 1
    else:
        return 1

    print(f"已选择：{path.relative_to(root).as_posix()}")
    print()
    print(content, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
