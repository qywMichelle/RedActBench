# RedActBench · 420 题冻结版

420 道任务包含 227 道 Medium、149 道 Hard-Regular 和 44 道 Hard-Challenge。12 个模型各有 420 条主轨迹，共 5,040 条。Claude-Opus-5.5、GPT-6.1-Sol 和 Gemini-3.8-Flash 另有 199 对 A/B 记录。每对 A/B 对应同一基础任务的两种配置。

[下载 Release 全部文件](https://github.com/qywMichelle/RedActBench/releases/tag/redactbench-420-v1)

| 文件 | 内容 |
| --- | --- |
| [任务清单](benchmark-manifest.json) · [筛选记录](benchmark-selection.json) | 每题的来源、文件位置、哈希及入选情况 |
| [A/B 清单](counterfactual-199.json) | 199 对基础任务和 398 个世界配置的对应关系 |
| [评分总表](all_metrics.xlsx) · [任务指标](task_metrics.csv) · [六维评分](six_dimensions.csv) | GCR、LCR、TSR 及行为质量指标 |
| [逐题 TSR](tsr_comparison_details.csv) · [各模型有效分母](tsr_comparison_counts.csv) | 区分有轨迹与有有效评分的记录，保留原始缺失状态 |
| [分析报告](analysis.html) | 下载后用浏览器打开，含主实验和后续失败轨迹分析 |

## Release 文件布局

- `tasks-420.tar.zst` 解压后为 `data/`，包含任务输入、隐藏环境、评分规则、运行时、附件、参考轨迹及配对配置。清单中常规题路径相对 `data/`，挑战题路径相对 `data/hard_case_50/`。
- 12 个以模型命名的压缩包分别包含该模型的完整冻结目录。将它们解压到 `final_eval_420/`，可按原目录结构合并查阅。
- `evaluation-index.tar.zst` 从根目录解压，补齐 `final_eval_420/` 下的索引、核验清单、评分总表和评估说明。
- `analysis-reports.tar.zst` 包含 HTML、Excel、图表及审计材料。最新失败分析为 `RedAct420-failure-report.html`。
- `SHA256SUMS` 列出每个压缩包的 SHA-256。

从空目录下载并还原完整布局，需要 GitHub CLI、GNU tar 和 zstd。

```bash
gh release download redactbench-420-v1 -R qywMichelle/RedActBench
sha256sum -c SHA256SUMS
tar --zstd -xf tasks-420.tar.zst
tar --zstd -xf evaluation-index.tar.zst
for archive in Claude-*.tar.zst DeepSeek-*.tar.zst GLM-*.tar.zst GPT-*.tar.zst Gemini-*.tar.zst Kimi-*.tar.zst Qwen*.tar.zst; do
  tar --zstd -xf "$archive" -C final_eval_420
done
mkdir -p analysis
tar --zstd -xf analysis-reports.tar.zst -C analysis
```

`current400` 和 `hard50` 是历史来源目录名，本版分别收录其中 376 和 44 题。旧评分表中的 easy 对应本版 Medium。子集经过事后筛选，模型运行状态、历史评分与重评说明保存在评估包中。
