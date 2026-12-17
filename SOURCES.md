# 规章文本与官方线索

[按地区查看](地区/README.md) · [分省清单](data/规章清单) · [线索](线索.md) · [条款模型](CATALOG.md)

## 读法

2026 年 12 月 18 日整理。规章文本按**地区和版本**归档。省级政府文本 4,065 份，市、自治州政府文本 3,853 份。按地区和原题名合并有 7,884 组，同题名可能对应不同年份的决定。文本数量不能直接用作现行有效规章数。

| 来源状态 | 文本数 | 处理 |
|---|---:|---|
| 上游标为有效 | 7,597 | 未逐件核实修订、废止和有效期 |
| 历史版本 | 32 | 保留版本沿革，不作为当前规则使用 |
| 上游标为待施行 | 1 | 需另核施行日期 |
| 待复核 | 288 | 补充来源独有的文本，需核对文种和版本 |

每个清单行保留地区代码、题名、上游日期与令号、原址、复核提示、正文 SHA-256 等。编号对应同地区 `本级/规章原文/编号.txt`。上游日期可能为空或对应早期版本，日期和令号均须回查题注。目录中的官网链接来自来源记录，可能迁移、失效或指向汇编页。非政府域名的原始地址只作清单线索。

## 取得和整理

1. 主来源为 [tlgzs/china-law-search 发布的 2026.12.17.1 数据](https://github.com/tlgzs/china-law-search/releases/tag/data-2026.12.17.1)，见[上游采集程序](https://github.com/tlgzs/china-law-search/blob/main/ingest/ingest_gjgzk_rules.py)和[国家规章库](https://www.gov.cn/zhengce/xxgk/gjgzk/)。只选地方政府规章。按上游记录顺序拼合条号与条文，保留全文型记录，去掉两处关闭窗口文案和一处尾部解读链接。条文级数据可能缺章名、段落、表格、附件或修订题注。上游标记和抽取结果均可能有误。
2. 补充来源为 [laubeing-droid/legal-cn-core-codices 固定版本](https://github.com/laubeing-droid/legal-cn-core-codices/tree/9c2db640d5c38228da8cd8c4220086546dff7d59)。该项目的目录、汇编、数据元及编码等策展材料采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。本库按地区重排，提取题名、日期、原文链接并生成短编号，去掉 Markdown 外层格式，保留逐条底本链接。引用或再利用相应策展材料时请保留作者、来源、许可与改动说明。
3. 主来源有 7,636 条版本记录。在[排重与错配表](data/规章排重与错配.csv)隔离 2 条重复和 4 条题文错配。补充来源共 6,194 条，其中 5,687 条按同地区原址关联，219 条按地区和规范化题名关联，余下 288 条单列待核。主来源有 8 条缺文，以匹配的补充底本补入并标注。合并后有 245,815 条来自主来源的条文或全文记录，另有 296 份直接取自补充底本的文本。条文记录数不能视为独立法条数。
4. 按地区和题名、来源地址、正文摘要及[原库目录](https://github.com/reaganm99/China-Local-Law-in-Lean/blob/5ce2adec35622e47b5e21bb21c2b4f1baa520218/data/inventory.csv)检查重复。内容相近、改题、修订日期不同或来源误标仍需人工核实。文件已入条款模型时，同版本只链接一次，不另算一份正文。

## 其他规范性文件

[官方线索表](data/官方线索.csv)按制定机关收集具体题名和原网页。发布通报、目录、已期满措施及分类存疑材料只供追溯。文件是否具有普遍约束力、能否反复适用，须核查制定依据、内容和当地备案制度。未找到本地文本不意味着该地没有规章。地区、盟的材料按行署等实际制定机关归类。县区、乡镇、街道文件不列作地方政府规章。

[省级检索入口](data/地区检索入口.csv)依地方政府、人大网站及[公开数据库导航](https://github.com/high0/china-legal-compliance-databases)整理，保留政府域名入口。河南、甘肃暂列省政府门户。检索入口不计作文件。区划来源及其他文种的判定依据见[收录口径](SCOPE.md)。

## 离线复核与重建

日常运行 `python3 -B scripts/catalog.py --check`，检查文本摘要、未登记文件、归属、重复内容、来源关联和目录。重建文本另需以下三个文件。

- 下载主来源发布页中的 `law_data-2026.12.17.1.db.gz`，压缩包 SHA-256 为 `5d2a0ca1401c1dd21299d4547cad56231851e3e61b0dcd6b0be81799929cf15f`。解压后保存为 `law_data.db`。
- 将[固定版本的补充数据归档](https://codeload.github.com/laubeing-droid/legal-cn-core-codices/tar.gz/9c2db640d5c38228da8cd8c4220086546dff7d59)保存为 `alt.tar.gz`。程序核对解压后的数据库和补充归档的摘要，不运行上游代码。
- 下载上文原库目录的原始 CSV，保存为 `inventory.csv`。

```sh
python3 -B scripts/rule_import.py --database law_data.db --supplement alt.tar.gz --against inventory.csv
```

默认逐字节比对。要重新生成正文和规章清单，增加 `--write`，随后运行 `python3 -B scripts/catalog.py`。官方线索和地区检索入口由人工核录，独立保存。正式援引时请核对制定机关公布的标准文本。
