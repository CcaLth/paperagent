# Paper Agent 4.0

## 部署

项目位于 PaperAgent4，独立服务地址为 127.0.0.1:8771。旧版 3.7.1 的项目、应用、数据库和密钥均有自己的位置。4.0 初始数据采用一致性 SQLite 快照和文件副本，之后两边独立编辑。

## 工作流

```mermaid
flowchart TD
 A[学科识别与查询规划] --> B[工具检索]
 B --> C[相关性评估]
 C -->|需要更多候选| A
 C --> D[引文扩展]
 D --> E[用户选文]
 E --> F[逐篇 PDF 解析]
 F --> G[按需取证]
 G --> H[AI 研读]
 H --> I[证据核查]
 I -->|需要补查且预算允许| J[反思检索]
 J --> H
 I --> K[保存报告]
```

- LangChain 模型适配器复用现有 DeepSeek / OpenAI 兼容配置及使用量记录。原生工具调用返回 Pydantic 对象，提供 JSON 兼容路径。
- 搜索、引文扩展、PDF 解析和 RAG 检索以 LangChain Tools 封装。
- LangGraph 研究图使用 agent_checkpoints.sqlite3 保存状态，agent_tasks.sqlite3 保存任务列表与恢复信息。每次研究最多 3 轮搜索、7 次关键词工具调用、2 次引文扩展、2 次证据补查。模型调用默认最多 14 次，近似预算 60,000 tokens。问答默认最多 8 次模型调用。
- 模型配置和 API Key 在运行时提供，任务状态中不保存密钥。选文中断保存候选；应用重启后可在研读历史恢复。已生成报告后删除对应检查点。
- 论文引用限定已呈现给生成节点的证据编号。模型答案经过独立复核节点，未通过的模型结论不进入最终报告。
- PDF、OCR、表格原图、VLM、导出和文献库沿用 3.7.1 模块。

## 离线评测

启动 `python evaluate_agent4.py --metadata-only` 可重跑固定公开语料相关性评测。语料包含 STM32、ESP32、RAG、LLM Agent、视觉、控制和电子工程，并加入 STM 显微镜干扰论文。

如需重跑真实 PDF 证据检查，可从 arXiv 下载评测使用的 9 篇论文到 `evaluation/pdfs/`，然后执行 `python evaluate_agent4.py`。在项目根目录执行以下命令即可准备 PDF（需要网络）。

```sh
mkdir -p evaluation/pdfs
for id in 1707.01947 1807.05290 2005.11401 2010.11929 2109.12886 2210.03629 2310.11511 2505.24081 2509.10029; do
    curl -fL "https://arxiv.org/pdf/$id" -o "evaluation/pdfs/$id.pdf" || break
done
```

结果文件为 evaluation/results.json。固定语料指标为小样本回归参考，线上搜索与真实模型语义准确率仍需使用配置后的模型及独立人工标注评测。估计 Token 预算用于限制工作流，实际计费应以服务商返回用量为准。
