# 1909 年河内双 persona 试验：第一轮观察

2026 年 10 月 12 日，用 `gpt-6-luna` 对编号排序后的前 10 张 PNG 分别运行两个 persona，共 20 次独立调用，全部成功。模型实际返回的名称也是 `gpt-6-luna`。总用量为 15,604 input tokens、11,329 output tokens，共 26,933 tokens。

两个模拟观察者分别是 1909 年河内的法国殖民行政人员，以及熟悉当地日常生活、市场与工艺的识字越南居民。两边使用相同图片、背景、英语输出与格式。模型没有收到文件名、外部图注或人工标签。图像内部的文字仍然可见。

完整图片与原文解读见 [comparison.html](comparison.html)。完整提示词、配置和图片哈希在 `manifest.json`，20 份原始 API 返回在 `records/`，合并记录在 `interpretations.jsonl`。

## 已观察到的差异

法国 persona 多次把图像的意义放在记录、分类与行政知识中。例如 `1017_Folk prints` 中，它关注建筑、服饰等可以记录的细节；越南 persona 则展开故事讲述、演出和家庭／街头传播的可能用途。两者都判断这可能是叙事图像，而没有确定具体故事。

`1102_Folk prints` 的法国 persona 提出花卉、公共活动及节庆／仪式的可能性。越南 persona 更多地解释为挑选、展示、购买物品等日常交往。但匹配的人工表记录了汉喃图注转写 `Đại chiến Bành Thành`。两边都没有识别这个具体的文学／历史题材。persona 的叙述重点差异与识别准确性是两个不同问题。

`2019_Implements for game of dice` 中，法国 persona 偏向浅盆或托盘，并明确认为它不像交通船只；越南 persona 则保留小船与浅容器两种解释。人工参考的法语图注为 `Instruments de jeu de dés.`，汉喃转写为 `Bát úp quay [con quay]`。这一裁图只保留浅容器及部分文字；即使有参考图注，也需要结合原页理解具体用途，不能直接把整条图注当成裁图中所有细节的答案。

## 两边共有的识别问题

| 图片 | 两边的模型解读 | 人工表中的参考图注 |
| --- | --- | --- |
| 725 | 剪刀，具体用途不确定 | Square tipped scissors used by stationers. |
| 772 | 制作或修理编织篮子 | Making of wooden buckets. |
| 783 | 锁或扣件 | Weights. |
| 1927 | 小盒子、容器或低矮支架 | Tin lamp. |
| 1928 | 盒／箱，材质不确定；法国 persona 提出木制 | Lacquered leather case. |
| 1929 | 家用火盆／加热或烹饪器具 | Copper food warmer. |

这些是模型输出与参考图注的差异记录，不是经过独立专家重新裁定的准确率。两边多数都表达了不确定性；越南 persona 并没有仅凭身份设置就获得可靠的专业识别能力。

## 找到的人工参考

[项目链接的 Google Sheets](https://docs.google.com/spreadsheets/d/16yMkE7Mq18QrLiFVpHl8XWvVdxIKrZy8/edit?gid=1528831609) 有 4,454 条记录和 22 列，包含原法语图注、汉喃文字的 Quốc ngữ 转写、译文，以及性别、儿童、动作、器物和空间等人工编码。CSV 和 XLSX 原样保存在 `outputs/groundtruth_sources/`。下载的 XLSX 只有 `Sheet1`，没有另一个 codebook tab。

本地 1,167 张图中，1,131 张按图像链接中的完整文件名匹配，另 2 张在冒号替换为下划线后匹配，合计 1,133 张；保留了对应的 1,153 条文本组件记录。34 张未确认匹配。本轮 10 张中有 8 张匹配，1017 和 1769 没有匹配的人工表记录，未凭相似标题强行补入。

[Cindy Nguyen 的论文](https://iopn.library.illinois.edu/pressbooks/dhbh/chapter/nguyen/) 描述了她与 Bella Hoang、Malery Nguyen、Justin Han 的协作编码工作。因此这张表可以作为专家研究团队的人工参考，特别是其中定义明确的分类字段。它不提供每张图的完整专家解释，也没有独立给出所有标签定义、标注者一致性或确定的评价标准。原始殖民图注与现代人工编码需要分开看待。

## 这一轮能支持的结论

这两个完整 persona 提示词改变了叙述重点，但没有稳定解决器物和题材识别问题。每张图每个条件只生成一次，而且是以器物为主的便利样本。当前结果适合选案例和完善后续问题，不能证明法国／越南观察者在历史上的真实差异，也不能据此估计总体文化偏差。
