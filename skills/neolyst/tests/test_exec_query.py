"""exec 命令集成测试 — 通过 CLI 入口查询真实数据库。"""

import json
import sys
from io import StringIO
from unittest import mock

import pytest

skill_root = __file__
from pathlib import Path
skill_root = Path(__file__).parent.parent
if str(skill_root) not in sys.path:
    sys.path.insert(0, str(skill_root))

from scripts.cli import main


def test_exec_query_report_type(neolyst_client):
    """exec 查询 report_type 字典表，返回活跃记录。"""
    old_stdout = sys.stdout
    sys.stdout = StringIO()
    try:
        with mock.patch("scripts.cli.get_client", return_value=neolyst_client):
            exit_code = main(["exec", 'result = client.table("report_type").select("report_type,name,sort").eq("is_active", True).order("sort").execute()'])
    finally:
        output = sys.stdout.getvalue()
        sys.stdout = old_stdout

    assert exit_code == 0
    data = json.loads(output)
    assert data["ok"] is True
    rows = data["results"]["rows"]
    assert len(rows) >= 1
    assert rows[0]["report_type"] == "company"
    assert rows[0]["sort"] == 1


def test_exec_query_rating(neolyst_client):
    """exec 查询 rating 字典表。"""
    old_stdout = sys.stdout
    sys.stdout = StringIO()
    try:
        with mock.patch("scripts.cli.get_client", return_value=neolyst_client):
            exit_code = main(["exec", 'result = client.table("rating").select("code,name,rank").order("rank").execute()'])
    finally:
        output = sys.stdout.getvalue()
        sys.stdout = old_stdout

    assert exit_code == 0
    data = json.loads(output)
    assert data["ok"] is True
    assert len(data["results"]["rows"]) >= 1


def test_exec_query_sector_tree(neolyst_client, test_sector_id):
    """exec 多行查询：先查 level 1 再查 level 2 子行业。"""
    old_stdout = sys.stdout
    sys.stdout = StringIO()
    try:
        with mock.patch("scripts.cli.get_client", return_value=neolyst_client):
            exit_code = main(["exec", f'''
l1 = client.table("sector").select("id,name_en,name_cn").eq("level", 1).eq("is_active", True).execute()
l2 = client.table("sector").select("id,name_en").eq("parent_id", "{test_sector_id}").eq("is_active", True).execute()
result = {{"level1_count": len(l1.data), "level2_count": len(l2.data)}}
'''])
    finally:
        output = sys.stdout.getvalue()
        sys.stdout = old_stdout

    assert exit_code == 0
    data = json.loads(output)
    assert data["ok"] is True
    assert data["results"]["level1_count"] >= 1
