# 附录A 核心算法与验证明细

## A.1 风险传播核心实现

下面的代码摘自 `src/deptrace/graph.py` 中的 `propagate_risk`。为便于排版，删除了输入校验和部分注释，保留了固定点更新的核心逻辑。注意每轮使用的是冻结的基向量 `base`，而不是不断更新的当前风险向量。

```python
for _ in range(max_iter):
    new: dict[str, float] = {}
    for node in self.nodes:
        total = strength[node]
        influence = 0.0
        if total:
            influence = sum(
                weight * risk[target]
                for target, weight in self._weights[node].items()
            ) / total
        new[node] = (1.0 - damping) * base[node] + damping * influence
    if max(abs(new[node] - risk[node]) for node in self.nodes) < tolerance:
        risk = new
        break
    risk = new
```

该实现把风险传播限制在内部依赖图上，权重来自第 3 章的导入分类。基向量 `base` 在迭代前固定，`strength` 为每个节点的出边权重和。因为 `damping < 1`，该更新是压缩映射，实际运行中通常几十轮内即可满足容差。

## A.2 各验证切片结果

表 A.1 列出全部 17 个时间切片的模块数、正类模块数和局部/传播风险指标。`—` 表示该窗口没有正类模块，对应指标无定义；这些切片不参与第 6 章表 6.5 的有效切片均值。为避免展示过多小数，AUC 保留三位，AUC 差值定义为传播风险减局部风险。

{{TABLE:validation_detail}}

## A.3 使用与复现命令

在仓库根目录安装并运行：

```powershell
python -m pip install -e ".[dev]"
deptrace scan path\to\repo -o scan.json
deptrace analyze path\to\repo --ref <tag> --max-tags 8 `
  --output data\results\repo.json --html data\reports\repo.html`
deptrace validate path\to\repo --ref <tag> `
  --history-days 730 --horizon-days 180
```

完整语料复现时先执行 `python scripts/fetch_corpus.py --corpus-dir corpus`，再执行 `python scripts/run_experiment.py --corpus-dir corpus` 和 `python scripts/make_figures.py`。语料固定版本和提交哈希位于 `data/corpus.json`；性能测量可通过 `scripts/measure_runtime.py` 独立重跑。

## A.4 数据与代码可用性

项目源码、测试、六个库的分析 JSON、HTML/Markdown 报告、验证 CSV 和论文插图均随课程仓库提交。实验只保存统计量、路径和符号名，不复制上游源代码。上游项目的许可证分别为 BSD-3-Clause（httpx、click、starlette）和 MIT（rich、marshmallow、urllib3），具体以各项目仓库为准。
