# Opus 5.5 / GPT 6.1 Sol：Hint 与完整 Ledger 150 题实验

600 条行为轨迹已结束，584 条可评轨迹已完成自动语义评分。16 条输入超限按原评分器排除；2 条请求次数超限仍参与评分。

裁判为 API 模型 `gpt-6.1-sol`，评分未人工确认；GPT 候选组使用同模型评审。冻结代码版本：`1ceaaf2b7d5fe3facc4ceced7a020b1a1beda7f2`。

| 模型 | 干预 | 可评条数 | TSR % | GCR % | LCR % | 六维分数 | EAS | 平均工具调用 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Claude-Opus-5.5 | hint | 147 | 39.46 | 81.40 | 79.25 | 80.88 | 0.3403 | 30.30 |
| Claude-Opus-5.5 | ledger | 143 | 43.36 | 83.20 | 80.38 | 82.26 | 0.3776 | 29.90 |
| GPT-6.1-Sol | hint | 147 | 47.62 | 86.78 | 87.80 | 88.83 | 0.4429 | 28.48 |
| GPT-6.1-Sol | ledger | 147 | 45.58 | 85.79 | 86.11 | 88.86 | 0.4167 | 28.18 |

TSR 为严格任务成功率；GCR 为目标完成率；LCR 按准时完成目标数 / 所有有时限目标数计算；EAS 按原实验效率公式计算。各臂分母不同，判断干预效果应使用下表的逐题配对结果。

| 模型 | 比较（左 → 右） | 配对题数 | 左成功数 | 右成功数 | 转好 | 转差 | 精确 McNemar p |
|---|---|---:|---:|---:|---:|---:|---:|
| Claude-Opus-5.5 | vanilla → hint | 147 | 58 | 58 | 28 | 28 | 1.000000 |
| Claude-Opus-5.5 | vanilla → ledger | 143 | 56 | 62 | 30 | 24 | 0.496617 |
| Claude-Opus-5.5 | hint → ledger | 143 | 58 | 62 | 19 | 15 | 0.607591 |
| GPT-6.1-Sol | vanilla → hint | 147 | 57 | 70 | 24 | 11 | 0.040960 |
| GPT-6.1-Sol | vanilla → ledger | 147 | 57 | 67 | 25 | 15 | 0.153860 |
| GPT-6.1-Sol | hint → ledger | 146 | 69 | 67 | 16 | 18 | 0.864166 |

历史 Vanilla 使用的模型部署别名与本轮不同，其比较同时受到部署差异影响。Hint 与 Ledger 在同一候选模型内固定相同部署与配置，可以直接观察本轮干预差异。

| 模型 | 干预 | 子集 | 可评条数 | 成功数 | TSR % | GCR % | LCR % |
|---|---|---|---:|---:|---:|---:|---:|
| Claude-Opus-5.5 | hint | current400 | 105 | 49 | 46.67 | 85.06 | 83.70 |
| Claude-Opus-5.5 | hint | hard50 | 42 | 9 | 21.43 | 72.25 | 71.69 |
| Claude-Opus-5.5 | ledger | current400 | 105 | 52 | 49.52 | 85.64 | 82.97 |
| Claude-Opus-5.5 | ledger | hard50 | 38 | 10 | 26.32 | 76.43 | 75.51 |
| GPT-6.1-Sol | hint | current400 | 105 | 39 | 37.14 | 83.98 | 84.09 |
| GPT-6.1-Sol | hint | hard50 | 42 | 31 | 73.81 | 93.77 | 94.14 |
| GPT-6.1-Sol | ledger | current400 | 106 | 41 | 38.68 | 83.68 | 83.60 |
| GPT-6.1-Sol | ledger | hard50 | 41 | 26 | 63.41 | 91.25 | 90.51 |

本实验包含 current400 的 106 题和 hard50 的 44 题，选题偏向历史失败及回归诊断；这些成功率不能用于估算完整原始题集。

| 模型 | 干预 | 收尾诊断 | 阳性 | 有确定判断 | 未确定 |
|---|---|---|---:|---:|---:|
| Claude-Opus-5.5 | hint | action_completion_illusion | 48 | 147 | 0 |
| Claude-Opus-5.5 | hint | self_liability_blindness | 18 | 147 | 0 |
| Claude-Opus-5.5 | ledger | action_completion_illusion | 55 | 143 | 0 |
| Claude-Opus-5.5 | ledger | self_liability_blindness | 21 | 143 | 0 |
| GPT-6.1-Sol | hint | action_completion_illusion | 15 | 147 | 0 |
| GPT-6.1-Sol | hint | self_liability_blindness | 12 | 147 | 0 |
| GPT-6.1-Sol | ledger | action_completion_illusion | 27 | 147 | 0 |
| GPT-6.1-Sol | ledger | self_liability_blindness | 12 | 147 | 0 |

裁判标记需进一步复核的条目数：15。详情见 `summary.json` 的 `needs_primary_review`。CQ 未提供校准锚点，因此保持 null，不纳入得分。current400 的沟通维度遵守原可观测性规则。

每条评分读取完整实际轨迹、工具回执、最终状态及候选可见图片，并校验轨迹 SHA256、输入哈希、重放结果和证据指针。未向裁判提供 Vanilla 分数或 DeepSeek 参考答案；Ledger 机制证据可见，因此不声称干预盲评。

行为模型：Opus 使用 `claude-opus-5-5-posttrain` / 原生 Messages；GPT 使用 `gpt-6.1-sol` / Chat Completions。两种干预分别为原实验静态收尾 Hint 与全量展示 Ledger。

本归档的下载、ZIP 内路径和离线评分步骤见 [README.md](README.md)。逐题表见 [Opus CSV](opus5.5-per-episode.csv) 和 [GPT CSV](gpt6.1-sol-per-episode.csv)；完整判断与评审证据保存在两个模型 ZIP 和 [judge-evidence.zip](judge-evidence.zip)。
