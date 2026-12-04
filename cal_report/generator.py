from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import html
import json
from pathlib import Path
import sys

from . import __version__
from .charts import bars, comparison
from .piiscan import format_findings, scan

TEMPLATE = Path(__file__).parent / "templates" / "report.html.j2"


def pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def _table(headers: list[str], rows: list[list[str]]) -> str:
    th = "".join(f"<th>{html.escape(v)}</th>" for v in headers)
    body = "".join("<tr>" + "".join(f"<td>{html.escape(str(v))}</td>" for v in row) + "</tr>" for row in rows)
    return f"<table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>"


def build_reports(data: dict, dataset_hash: str) -> tuple[str, str]:
    source = data["source"]
    health = data["health"]
    matching = data["matching"]
    switch = data["switch_impact"]
    current_h, candidate_h = health["current"], health["candidate"]
    current_m, candidate_m = matching["current"], matching["candidate"]
    title = "健康分与匹配校准对比报告"
    labels = [str(item["decile"]) for item in health["decile_churn"]]
    churn_cur = [float(item["current_rate"]) for item in health["decile_churn"]]
    churn_new = [float(item["candidate_rate"]) for item in health["decile_churn"]]
    intervals_current = [(float(item["ci_low"]), float(item["ci_high"])) for item in health["decile_churn"]]
    intervals_candidate = [(float(item["candidate_ci_low"]), float(item["candidate_ci_high"])) for item in health["decile_churn"]]
    parts = ["<h2>1. 数据来源</h2><div class=\"grid\">", f"<div class=\"card\"><b>数据类型</b><br>{html.escape(source['data_classification'])}</div>", f"<div class=\"card\"><b>数据截止日</b><br>{html.escape(source['cutoff_date'])}</div>", f"<div class=\"card\"><b>数据集 SHA-256</b><br><code>{dataset_hash}</code></div>", f"<div class=\"card\"><b>代码版本 / 随机种子</b><br>{html.escape(source['code_version'])} / {source['random_seed']}</div></div>"]
    parts += ["<h2>2. 健康分对比</h2>", _table(["指标", "当前权重", "候选权重"], [["AUC", f"{current_h['auc']:.3f}", f"{candidate_h['auc']:.3f}"], ["KS", f"{current_h['ks']:.3f}", f"{candidate_h['ks']:.3f}"]]), "<div class=\"charts\">", comparison("AUC / KS", {"AUC": current_h["auc"], "KS": current_h["ks"]}, {"AUC": candidate_h["auc"], "KS": candidate_h["ks"]}), bars("当前权重十分位流失率（橙色误差线为 95% CI）", labels, churn_cur, max_value=1.0, intervals=intervals_current), bars("候选权重十分位流失率（橙色误差线为 95% CI）", labels, churn_new, max_value=1.0, intervals=intervals_candidate), "</div>"]
    thresholds = health["threshold_scan"]
    best = max(thresholds, key=lambda row: float(row["score"]))
    parts.append("<h3>阈值扫描推荐组合</h3>" + _table(["阈值", "覆盖率", "精确率", "综合得分"], [[row["threshold"], pct(row["coverage"]), pct(row["precision"]), f"{row['score']:.3f}" ] for row in thresholds]) + f"<p>推荐：阈值 {best['threshold']}（综合得分 {best['score']:.3f}）。</p>")
    issues = health["quality_issues"]
    parts.append("<h3>子项质量问题</h3><ul>" + "".join(f"<li>{html.escape(item)}</li>" for item in issues) + "</ul>")
    metric_names = [("ndcg_at_10", "NDCG@10"), ("precision_at_k", "Precision@K"), ("supply_coverage", "供给覆盖率"), ("gini", "基尼系数"), ("new_member_exposure", "新会员曝光")]
    parts += ["<h2>3. 匹配对比</h2>", _table(["指标", "当前", "候选"], [[label, f"{current_m[key]:.3f}", f"{candidate_m[key]:.3f}"] for key, label in metric_names]), "<div class=\"charts\">", comparison("匹配指标对比", {label: current_m[key] for key, label in metric_names}, {label: candidate_m[key] for key, label in metric_names}), "</div><h3>行为特征消融结果</h3>", _table(["移除特征", "NDCG@10", "变化"], [[row["feature"], f"{row['ndcg_at_10']:.3f}", f"{row['delta']:+.3f}"] for row in matching["ablation"]])]
    parts += ["<h2>4. 切换影响预估</h2>", f"<p>状态会变化的企业数：<b>{switch['status_change_count']}</b>；Top-10 变化比例：<b>{pct(switch['top10_change_ratio'])}</b>。</p>", f"<p class=\"meta\">依据切换验证脚本输出：{html.escape(switch['source'])}（虚构 JSON 桩数据）。</p>", "<h2>5. 结论候选与风险</h2>", "<ul>" + "".join(f"<li>{html.escape(item)}</li>" for item in data["conclusions"]) + "</ul>", "<p class=\"risk\"><b>风险：</b>指标来自虚构样例，区间依赖输入估计；请复核数据质量、分群影响与阈值后再决定是否采纳。报告本身不执行权重切换。</p>"]
    body = "\n".join(parts)
    template = TEMPLATE.read_text(encoding="utf-8")
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    document = template.replace("{{TITLE}}", html.escape(title)).replace("{{GENERATED_AT}}", generated).replace("{{CUTOFF}}", html.escape(source["cutoff_date"])).replace("{{BODY}}", body)

    md = [f"# {title}", "", "> 本报告为校准建议，需数据管理员与运营主管复核后才能生效", "", "## 1. 数据来源", "", f"- 数据类型：{source['data_classification']}", f"- 数据截止日：{source['cutoff_date']}", f"- 数据集 SHA-256：`{dataset_hash}`", f"- 代码版本：{source['code_version']}", f"- 随机种子：{source['random_seed']}", "", "## 2. 健康分对比", "", "| 指标 | 当前权重 | 候选权重 |", "|---|---:|---:|", f"| AUC | {current_h['auc']:.3f} | {candidate_h['auc']:.3f} |", f"| KS | {current_h['ks']:.3f} | {candidate_h['ks']:.3f} |", "", "| 十分位 | 当前流失率 | 当前 95% CI | 候选流失率 | 候选 95% CI |", "|---|---:|---:|---:|---:|"]
    md += [f"| {row['decile']} | {pct(row['current_rate'])} | {pct(row['ci_low'])}–{pct(row['ci_high'])} | {pct(row['candidate_rate'])} | {pct(row['candidate_ci_low'])}–{pct(row['candidate_ci_high'])} |" for row in health["decile_churn"]]
    md += ["", "### 阈值扫描", "", "| 阈值 | 覆盖率 | 精确率 | 综合得分 |", "|---:|---:|---:|---:|"] + [f"| {r['threshold']} | {pct(r['coverage'])} | {pct(r['precision'])} | {r['score']:.3f} |" for r in thresholds]
    md += [f"", f"推荐组合：阈值 {best['threshold']}（综合得分 {best['score']:.3f}）。", "", "子项质量问题："] + [f"- {item}" for item in issues]
    md += ["", "## 3. 匹配对比", "", "| 指标 | 当前 | 候选 |", "|---|---:|---:|"] + [f"| {label} | {current_m[key]:.3f} | {candidate_m[key]:.3f} |" for key, label in metric_names]
    md += ["", "### 行为特征消融", "", "| 移除特征 | NDCG@10 | 变化 |", "|---|---:|---:|"] + [f"| {r['feature']} | {r['ndcg_at_10']:.3f} | {r['delta']:+.3f} |" for r in matching["ablation"]]
    md += ["", "## 4. 切换影响预估", "", f"- 状态会变化的企业数：{switch['status_change_count']}", f"- Top-10 变化比例：{pct(switch['top10_change_ratio'])}", f"- 来源：{switch['source']}（虚构 JSON 桩数据）", "", "## 5. 结论候选与风险", ""] + [f"- {item}" for item in data["conclusions"]] + ["", "风险：指标来自虚构样例，区间依赖输入估计；请复核数据质量、分群影响与阈值后再决定是否采纳。报告本身不执行权重切换。", ""]
    return document, "\n".join(md)


def generate(input_path: Path, out_dir: Path) -> tuple[Path, Path]:
    raw = input_path.read_bytes()
    dataset_hash = hashlib.sha256(raw).hexdigest()
    data = json.loads(raw.decode("utf-8"))
    document, markdown = build_reports(data, dataset_hash)
    findings = scan(document + "\n" + markdown)
    if findings:
        raise ValueError(format_findings(findings, str(input_path)))
    out_dir.mkdir(parents=True, exist_ok=True)
    html_path, md_path = out_dir / "calibration_report.html", out_dir / "calibration_report.md"
    html_path.write_text(document, encoding="utf-8")
    md_path.write_text(markdown, encoding="utf-8")
    return html_path, md_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成离线校准 HTML 与 Markdown 报告")
    parser.add_argument("--input", type=Path, required=True, help="校准运行 JSON")
    parser.add_argument("--out", type=Path, required=True, help="报告输出目录")
    args = parser.parse_args(argv)
    try:
        paths = generate(args.input, args.out)
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    for path in paths:
        print(f"生成：{path}")
    return 0
