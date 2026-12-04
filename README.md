# 校准对比报告生成器

本项目将一次校准运行 JSON 汇总为 Markdown 摘要和单文件 HTML。HTML 的样式及图表 SVG 均写在文件内，不加载网络资源。

## 运行

要求 Python 3.11+。从仓库根目录运行：

```sh
python -m cal_report --input sample_data/calibration_run.json --out out/
```

生成 `out/calibration_report.html` 与 `out/calibration_report.md`。数据集 SHA-256 在报告生成时按输入文件字节计算。生成器先渲染两种报告并扫描全文；发现手机号格式、18 位统一社会信用代码格式或电子邮件地址格式时，会拒绝写出报告，并在错误信息列出输入文件、报告行列和命中上下文。

## 测试

```sh
python -m pip install -r requirements.txt
python -m pytest
```

测试覆盖报告章节与复核声明、内嵌 SVG 和无外链、阈值推荐，以及三类 PII 命中拒绝和位置输出。当前样例运行结果为 6 passed（Python 3.14.3）。单命令运行与测试输出截图保存在 `screenshots/cli-output.png`；断网渲染截图保存在 `screenshots/offline-report.png`（本地文件用 Edge 打开时禁用了 DNS 解析）。

## 输入 JSON

`sample_data/calibration_run.json` 是字段示例，所有数据均为合成演示值。必需顶层字段为 `source`、`health`、`matching`、`switch_impact`、`conclusions`。健康分数据包括当前/候选 AUC 与 KS、十分位流失率及置信区间、阈值扫描和质量问题；匹配数据包括 NDCG@10、Precision@K、供给覆盖率、基尼系数、新会员曝光与行为特征消融；切换影响包括状态变化数、Top-10 变化比例和结果来源。

置信区间作为校准运行输入提供；生成器原样展示区间，不自行估计区间或训练模型。阈值推荐选择 `score` 最高项。输入应为 UTF-8 JSON，并确保所有展示文本不含个人信息格式。

## 对接点与边界

切换影响数据当前来自虚构 JSON 字段 `switch_impact`，其 `source` 标记预期的切换验证脚本输出。上游接入时，将该脚本的状态变化企业数和 Top-10 变化比例映射到相同字段即可。本工具只汇总已有校准结果，不训练或切换权重、不连接数据库、不处理真实会员资料。PII 扫描按格式检测，不能证明输入数据已匿名化。
