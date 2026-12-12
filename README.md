# Code Search Scorecard · 代码检索回归评估器

对比两版代码检索的排序结果，回答两个问题：前 K 个片段覆盖了多少标注文件？第一个相关文件排在第几位？评估器读取本地 JSON，列出退步的查询和漏掉的文件，可作为检索变更的回归检查。

## 快速开始

需要 Python 3.10 或更新版本。使用 Python 标准库。

```bash
python scorecard.py replay_fixture.json --k 3
python -m unittest -v
```

`replay_fixture.json` 包含三组人工构造的查询和结果。以下数值用于核对评估器的计算。

| 指标 | 基线 | 候选 |
| --- | ---: | ---: |
| Recall@3 | 0.8333 | 1.0000 |
| MRR@3 | 0.6111 | 0.8333 |

## 用自己的检索结果评估

为每条查询维护唯一的 `id` 和相关文件列表 `relevant_files`。在两个配置下分别运行同一条查询，保持检索路径、结果截断位置和标注口径一致。把两份响应放入同一条记录的 `baseline` 和 `candidate`。每份响应包含 `success: true`、`offset: 0` 和按原排名排列的 `results`，每项至少提供 `file_path`。

```json
{
  "queries": [
    {
      "id": "cache-key",
      "relevant_files": ["src/cache.py"],
      "baseline": {
        "success": true,
        "offset": 0,
        "results": [{"file_path": "src/other.py"}, {"file_path": "src/cache.py"}]
      },
      "candidate": {
        "success": true,
        "offset": 0,
        "results": [{"file_path": "src/cache.py"}]
      }
    }
  ]
}
```

例如，可在已建立索引的 CocoIndex Code 项目根目录运行 `ccc search "build cache key" --json --limit 3` 获取一份响应。导出时将 `--limit` 设为至少 K，便于两次评估比较相同深度。[CocoIndex Code JSON 搜索入口](https://github.com/cocoindex-io/cocoindex-code/blob/a552c3975b6fe611b96f275959cf255320980f99/src/cocoindex_code/cli.py#L701)

## ✨ 改进点 (My Contributions)

- 以相关文件为标注单位，在前 K 个原始片段中按文件去重计数，再除以标注文件数。重复片段占用原排名位置。各查询的 Recall@K 等权平均。
- 在前 K 个片段中记录首个相关文件的原始位次。MRR@K 是各查询首命中位次倒数的平均值，缺失命中的查询计为 0。
- 输出每条查询的首命中位次、命中与漏检文件及退步指标。即使均分上涨，单条查询的任一指标下降也会返回退出码 `1`。

CLI 将报告写入标准输出。退出码 `0` 表示各查询均未退步，`1` 表示存在退步，`2` 表示输入无效或不可读取。

## 许可证

[MIT](LICENSE)。评估器由 hft25 独立实现，输入格式参考 CocoIndex Code 的搜索响应。
