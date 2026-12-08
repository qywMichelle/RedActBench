# Hint 与完整展示 Ledger · 150 题同伴实验

用同一模型在同一批题上分别运行 Hint 和 Ledger，各 150 条轨迹。两位同事分别负责 Claude 和 GPT 时，每人运行 300 条。已冻结的 Vanilla 成绩位于 `baseline/`。选题使用原实验的 68 道三模型共同失败、65 道部分失败和 17 道回归对照。此分布用于干预诊断，不能据此估算整个 420 题的 TSR。

[一键下载实验包和 DeepSeek 对照轨迹](https://github.com/qywMichelle/RedActBench/releases/tag/hint-full-ledger-150-v1)。实验包解压后，在含有 `benchmark.py` 的目录执行命令。使用 Git 的同事可直接进入 `experiments/hint-ledger-150/`。两种方式均含本次所需的任务数据。

## 安装与验证

在 Linux 或 macOS 上使用 Python 3.10+。CairoSVG 需要系统 Cairo 动态库（例如 Ubuntu 的 `libcairo2`）。

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python benchmark.py verify
```

预期输出为 current400 的 106 题与 hard50 的 44 题校验成功。脚本核对输入、rubric、公开工具说明和运行时文件的 SHA，逐题初始化模拟器并解析图片。模型每轮仅接收该轮协议允许的公开观察、历史和已揭示图片；运行目录中的隐藏状态和评分材料供本地模拟器、评分器使用。

## Claude 与 GPT 怎么跑

以下命令使用冻结基线所用的 OpenAI 兼容 chat completions 协议和部署别名。请设置自己有权限访问的**完整**接口 URL；实际部署别名与示例不同时，修改 `--deployment`，保留 `--model` 作为冻结数据对应的实验名称。不要将密钥写进仓库或结果文件。

```bash
read -rsp 'API key: ' REDACT_API_KEY; echo
export REDACT_API_KEY
read -rp 'Full chat completions URL: ' MODEL_URL

# 先验证单题，然后全量运行。相同配置和输出目录可续跑。
python benchmark.py run --model Claude-Opus-5.5 --deployment claude-opus-5-5-science \
  --provider openai --url "$MODEL_URL" --case batch_001_en/t1-03
python benchmark.py run --model Claude-Opus-5.5 --deployment claude-opus-5-5-science \
  --provider openai --url "$MODEL_URL" --workers 4

# 在 GPT 端点对应的 shell 中设置该端点的 MODEL_URL 和 REDACT_API_KEY。
python benchmark.py run --model GPT-6.1-Sol --deployment gpt-6.1-sol-science \
  --provider openai --url "$MODEL_URL" --workers 4
```

OpenAI 兼容入口默认使用 Bearer 鉴权，网关使用 `api-key` 头时添加 `--auth api-key`。Claude 原生 Messages 入口使用 `--provider anthropic --url "$MESSAGES_URL"`，以 `x-api-key` 鉴权。该适配使用原生内容块传图和网关默认采样。应在两组间固定同一端点、模型部署和生成配置；如需与历史 Vanilla 尽量一致，使用同一兼容网关。兼容模式默认 max_tokens 16384、temperature 1、top_p 0.95、seed 0。改变配置时使用独立的 `--output`。

默认 `--arm both`，可用 `--arm hint` 或 `--arm ledger` 单跑。每次模型响应后写 checkpoint，续跑时核对请求哈希。HTTP 错误会保留已完成轮次，修复接口后可重复同一命令。各臂均有 200 次模型请求与 200,000 字符的单轮 prompt 上限，环境工具和任务预算由各题冻结 runtime 决定。

## 两种干预

- **Hint** 将相同的三项静态收尾检查附在每轮提示末尾，覆盖值守时段、结案与归档、变更后的历史义务同步。
- **Ledger** 使用最终的全量展示协议。模型在原动作同一层输出可选 `memory_ops`。每轮完整展示所有 ACTIVE、PENDING、REVIEW_NEEDED 条目及原备注，已 SYNCED 或 CANCELLED 条目退出展示。模拟器只执行环境动作。状态变化会重标记符合条件的旧条目，FINISH 最多被未结事项拦截一次。已关闭条目不会因新变化自动重新打开。实现见 `eval/obligation_memory.py` 和 `eval/run_episode.py`。

## 回传与评分

运行结束后回传 `results/<模型名>/` 整个目录。请同时告知实际部署名和协议。每题都有原始模型动作文本、模型用量（接口提供时）、实际环境回执及最终状态。输入超限、服务异常和缺失判断分别记录。

负责人依据每题 rubrics、实际收件记录、时间窗、暴露证据及六维行为准则完成语义判断，将 JSON 写入与轨迹对应的 `<模型>/<arm>/<subset>/evaluation/judgments/<case>.json`。判断需绑定本次轨迹文件 SHA256 与输入哈希；参考文件可从 DeepSeek 对照包查阅。详见 `scoring-guideline.md`。

```bash
python benchmark.py score --model Claude-Opus-5.5 --output results
python compare.py results/Claude-Opus-5.5/per-episode-both.csv --model Claude-Opus-5.5
```

评分器重放轨迹并检查判断绑定，导出 TSR、GCR、LCR、EAS、六维总分、实际工具调用数及账本诊断。比较脚本逐题配对输出成功数、转好与转差数、双侧精确 McNemar 检验。每项比较的分母仅含双方均有评分的题。

## DeepSeek 复核对照

Release 的 `deepseek-hint-full-ledger-reference.zip` 含两个组各 150 条轨迹及逐题判断。解压到 `reference/` 后执行 `python benchmark.py score --model DeepSeek-V4.1-Flash --output reference`。Hint 有 145 条可评，Ledger 有 149 条可评（37 条严格成功），其余输入超限。公开轨迹移除了内部服务地址，保留原始轨迹文件哈希，配套判断已重新绑定公开文件；模型回复、动作及环境状态保留原值。
