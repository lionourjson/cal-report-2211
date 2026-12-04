import json
from pathlib import Path

import pytest

from cal_report.generator import generate
from cal_report.piiscan import scan

ROOT = Path(__file__).parents[1]
FIXTURE = ROOT / "sample_data" / "calibration_run.json"


def test_sample_generates_self_contained_reports(tmp_path):
    html_path, md_path = generate(FIXTURE, tmp_path)
    html_text = html_path.read_text(encoding="utf-8")
    md_text = md_path.read_text(encoding="utf-8")
    assert all(section in md_text for section in ("数据来源", "健康分对比", "匹配对比", "切换影响预估", "结论候选与风险"))
    assert "本报告为校准建议，需数据管理员与运营主管复核后才能生效" in html_text
    assert "<svg" in html_text and "<style>" in html_text
    assert "http://" not in html_text and "https://" not in html_text
    assert len(html_text.split("<svg")) - 1 >= 4


@pytest.mark.parametrize("needle", ["13812345678", "91350211M000100Y43", "member@example.invalid"])
def test_pii_in_report_is_rejected_with_position(tmp_path, needle):
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    data["conclusions"].append(f"Injected test value {needle}")
    infected = tmp_path / "infected.json"
    infected.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError) as caught:
        generate(infected, tmp_path / "out")
    message = str(caught.value)
    assert "PII_SCAN_REJECTED" in message and "行=" in message and needle in message
    assert not (tmp_path / "out").exists()


def test_scan_reports_all_hits_with_line_and_column():
    findings = scan("safe\ncall 13812345678 and user@example.invalid")
    assert [(item.line, item.column) for item in findings] == [(2, 6), (2, 22)]


def test_threshold_recommendation_is_best_score(tmp_path):
    _, md_path = generate(FIXTURE, tmp_path)
    assert "推荐组合：阈值 0.55（综合得分 0.708）。" in md_path.read_text(encoding="utf-8")
