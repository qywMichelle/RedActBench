# Hint 与完整 Ledger 150 题：Opus 5.5 / GPT 6.1 Sol

本目录归档 150 题 × Hint/Ledger 两组 × 两个模型，共 600 条原始行为轨迹、584 份有效自动评分，以及逐题成绩、配对比较和评分证据。16 条输入超限按原评分器排除，原始轨迹仍完整保留；2 条请求次数超限参与评分。

实验使用 `main` 的冻结提交 [`1ceaaf2`](https://github.com/qywMichelle/RedActBench/tree/1ceaaf2b7d5fe3facc4ceced7a020b1a1beda7f2/experiments/hint-ledger-150)。选题为 current400 的 106 题与 hard50 的 44 题，偏向历史失败和回归诊断，不能据此估算完整题集成功率。

| 模型 | 干预 | 可评条数 | TSR % | GCR % | LCR % | 六维分数 | EAS |
|---|---|---:|---:|---:|---:|---:|---:|
| Claude-Opus-5.5 | hint | 147 | 39.46 | 81.40 | 79.25 | 80.88 | 0.3403 |
| Claude-Opus-5.5 | ledger | 143 | 43.36 | 83.20 | 80.38 | 82.26 | 0.3776 |
| GPT-6.1-Sol | hint | 147 | 47.62 | 86.78 | 87.80 | 88.83 | 0.4429 |
| GPT-6.1-Sol | ledger | 147 | 45.58 | 85.79 | 86.11 | 88.86 | 0.4167 |

TSR 为严格任务成功率，GCR 为目标完成率，LCR 按准时完成目标数 / 全部限时目标数聚合，EAS 沿用原实验效率公式。Hint/Ledger 分母不同，干预比较使用原 `compare.py` 的逐题配对结果：

| 模型 | Hint/Ledger 配对题数 | Hint 成功数 | Ledger 成功数 | 转好 | 转差 | 精确 McNemar p |
|---|---:|---:|---:|---:|---:|---:|
| Claude-Opus-5.5 | 143 | 58 | 62 | 19 | 15 | 0.607591 |
| GPT-6.1-Sol | 146 | 69 | 67 | 16 | 18 | 0.864166 |

两模型的 Hint/Ledger 差异均未达到统计显著。历史 Vanilla 使用的部署别名与本轮不同，Vanilla 比较同时受到部署差异影响；完整三组配对结果见 [comparisons.json](comparisons.json)。

Opus 实际部署为 `claude-opus-5-5-posttrain`，使用原生 Messages；GPT 实际部署为 `gpt-6.1-sol`，使用 Chat Completions。同一候选模型的 Hint/Ledger 保持相同部署与配置。

裁判为 `gpt-6.1-sol`，按两个子集的原始冻结评分器进行自动语义评审；GPT 候选组属于同模型评审，全部评分尚未人工确认。15 条标记需进一步复核，见 [review-needed.json](review-needed.json)。CQ 未提供校准锚点，因此保持 null；current400 沟通维度遵守原可观测性规则。

评分读取完整实际动作、模型可见文本、工具回执、最终状态和候选可见图片，校验输入与轨迹 SHA、模拟器重放和证据指针。未向裁判提供 Vanilla 成绩或 DeepSeek 参考答案；Ledger 机制证据可见，因此不声称干预盲评。

| 文件 | 内容 |
|---|---|
| [Opus 完整 300 条轨迹与评分](opus5.5-all300.zip) | Hint 150 + Ledger 150，保留输入超限轨迹、原始动作与环境回执、290 份评分及原逐题 CSV |
| [GPT 完整 300 条轨迹与评分](gpt6.1-sol-all300.zip) | Hint 150 + Ledger 150，保留输入超限轨迹、原始动作与环境回执、294 份评分及原逐题 CSV |
| [全部评分证据](judge-evidence.zip) | 584 份判断、完整评审输入、裁判可见响应、证据指针、诊断、绑定和评分辅助源码快照 |
| [冻结实验与运行支持](frozen-experiment-and-run-support.zip) | 冻结 benchmark/eval/data/baseline、运行包装器、配置绑定、依赖及实际候选可见 PNG |
| [Opus 逐题表](opus5.5-per-episode.csv) / [GPT 逐题表](gpt6.1-sol-per-episode.csv) | 原评分器导出的 290 / 294 行成绩 |
| [评分报告](score-report.md) / [完整汇总](judge-summary.json) | 各臂指标、子集成绩、收尾诊断与复核标记 |
| [行为完成汇总](execution-summary.json) / [运行绑定](run-binding.json) | 全部 600 条覆盖、终止状态与原轨迹 SHA；行为汇总保留行为结束时快照 |
| [评分完成校验](judge-completion-verification.json) / [评分绑定](judge-binding.json) | 584 份评分的完成记录、原始输入和源码 SHA |
| [提交前检查](submission-checks.json) / [归档成员 SHA](archive-member-sha256.json) | ZIP CRC、600 条轨迹与 584 份评分绑定、原始成员字节比对 |
| [SHA256SUMS.json](SHA256SUMS.json) | 本目录所有分发文件的 SHA256 |

模型 ZIP 内路径为 `<模型>/<hint|ledger>/<current400|hard50>/trajectories/<case>.json`，评分为同组的 `evaluation/judgments/<case>.json`。模型和裁判已记录的全部可见内容保留原字节；没有补造推理内容。绑定中的绝对路径为原运行环境路径，迁移审核应核对输入及文件 SHA。

离线重现评分：解压冻结实验 ZIP，进入 `frozen-source/experiments/hint-ledger-150/`，按原 README 安装依赖；将两个模型 ZIP 解压到该目录的 `results/` 下，再执行：

```bash
python benchmark.py verify
python benchmark.py score --model Claude-Opus-5.5 --output results
python compare.py results/Claude-Opus-5.5/per-episode-both.csv --model Claude-Opus-5.5
python benchmark.py score --model GPT-6.1-Sol --output results
python compare.py results/GPT-6.1-Sol/per-episode-both.csv --model GPT-6.1-Sol
```

此独立实验使用自己的 `benchmark.py` 与冻结评分器；原测试包 `redact_bench.py check-run/export` 不支持这套轨迹格式。提交前已核对实验最终逐条重放校验，并完成 ZIP 导出、原始成员字节及绑定检查。打包与校验均为离线操作，没有重新运行候选模型或裁判。
