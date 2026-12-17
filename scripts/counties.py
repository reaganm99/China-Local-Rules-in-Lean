"""Index county-level records by issuer. Never sum the township subtree."""
from collections import defaultdict
from pathlib import Path
import csv
import io
if __package__:
    from .library import location, link, read, official
else:
    from library import location, link, read, official


def directories(root, nodes):
    seen, result = set(), defaultdict(list)
    for item in read(root/'data/区县官方目录.csv'):
        c, url = item['地区代码'], item['网址']
        n = nodes[c]
        if (n['level'] != 3 or n['name'] != item['地区'] or not official(url)
                or not item['范围与限制'].strip() or not item['栏目或文件'].strip()
                or (c, url) in seen or any('|' in v or '\n' in v for v in item.values())):
            raise ValueError(('区县目录来源不符', c, url))
        seen.add((c, url))
        result[c].append(item)
    return result


def add_sources(rows, items):
    if items:
        rows.extend(['## 本级官方目录与清理记录', ''])
        for r in items:
            rows.extend(['- '+link(r['栏目或文件'], r['网址']), '  - '+r['范围与限制']])
        rows.append('')


def county_pages(nodes, lib, sources, put):
    codes = sorted(c for c, n in nodes.items() if n['level'] == 3)
    groups = defaultdict(list)
    data = io.StringIO()
    out = csv.writer(data, lineterminator='\n')
    out.writerow(['地区代码','省级地区','地级地区','县级地区','类别','本级复核正文数','官方目录入口数','具名线索数','地区页面'])
    for c in codes:
        n = nodes[c]
        path = n['path']
        groups[path[0]].append(c)
        out.writerow([c, path[0], path[1] if len(path) > 2 else '', n['name'], n['kind'],
                      len(lib.norms[c]), len(sources.get(c, [])), len(lib.leads[c]), str(location(n)/'README.md')])
    put(Path('data/区县覆盖.csv'), data.getvalue().splitlines())

    def summary(cc):
        covered = sum(bool(lib.norms[c]) for c in cc)
        total = sum(len(lib.norms[c]) for c in cc)
        sourced = sum(bool(sources.get(c)) for c in cc)
        return f"{len(cc):,} | {covered:,} | {covered/len(cc):.2%} | {len(cc)-covered:,} | {total:,} | {sourced:,}"

    headings = ['| 类别 | 单位总数 | 已有正文 | 地区覆盖率 | 正文待补 | 正文份数 | 已登记目录入口的单位 |',
                '|---|---:|---:|---:|---:|---:|---:|']
    provinces_with_text = sum(any(lib.norms[c] for c in cc) for cc in groups.values())
    provinces_with_sources = sum(any(sources.get(c) for c in cc) for cc in groups.values())
    text_only = sum(bool(lib.norms[c]) and not sources.get(c) for c in codes)
    dirs_only = sum(bool(sources.get(c)) and not lib.norms[c] for c in codes)
    both = sum(bool(lib.norms[c]) and bool(sources.get(c)) for c in codes)
    covered = both + text_only
    total_texts = sum(len(lib.norms[c]) for c in codes)
    index = ['# 全国区县规范性文件索引', '',
             '[首页](README.md) · [全部县级市](县级市.md) · [逐地统计表](data/区县覆盖.csv) · [官方目录与适用范围](data/区县官方目录.csv) · [正文清单](规范性文件.md#县级)', '',
             f'**地区覆盖率 {covered/len(codes):.2%}**。在 {len(codes):,} 个县级单位中，{covered:,} 个已有至少一份本级复核正文，共 {total_texts:,} 份。每个地区只计一次。只有目录或线索的地区不计入。', '',
             f'已收正文涉及 {provinces_with_text} 个省级地区，目录入口涉及 {provinces_with_sources} 个省级地区。其中 {both} 个县级单位既有正文又有目录入口，{text_only} 个已有正文但待补目录入口，{dirs_only} 个已登记目录入口但待补正文。', '',
             '按制定机关所在层级统计。点省名查看每个区县的正文、官方目录入口及线索。点地区名可读本级文件并核对出处。', '',
             '仅计已通过文种和隐私复核的县级正文，含历史文件。省市文件、乡镇和街道文件均不计入。目录入口含清理决定、备案目录和上级政府指向的专栏，可能只覆盖特定年份、机关或事项。栏目、线索和正文可能重合，不能相加。', '',
             '“正文待补”表示库内尚无该地区的复核正文。已有正文也可能缺件。表中地区数以本库区划快照为准，不能推算全国文件总量或现行有效数量。', '',
             '## 按县级行政区类别', ''] + headings
    for kind in dict.fromkeys(nodes[c]['kind'] for c in codes):
        subset = [c for c in codes if nodes[c]['kind'] == kind]
        index.append(f'| {kind} | {summary(subset)} |')
    index.extend([f'| **全国** | {summary(codes)} |', '', '## 按省级地区', '',
                  headings[0].replace('类别', '省级地区'), headings[1]])
    for province, cc in groups.items():
        file = Path('区县目录', province+'.md')
        index.append(f'| {link(province, str(file))} | {summary(cc)} |')
        rows = [f'# {province}县级规范性文件索引', '', '[全国区县](../区县索引.md) · [正文清单](../规范性文件.md#县级) · [官方目录说明](../data/区县官方目录.csv)', '',
                '点区县名查看本级正文、出处和目录的适用范围。只计本级复核正文，含历史文件。零表示仍待补录。目录链接只作查找入口。', '',
                '| 地级地区 | 县级地区 | 类别 | 代码 | 正文份数 | 官方目录与清理记录 | 具名线索数 |',
                '|---|---|---|---|---:|---|---:|']
        for c in cc:
            node = nodes[c]
            city = node['path'][1] if len(node['path']) > 2 else '—'
            page = link(node['name'], '../'+str(location(node)/'README.md'))
            urls = ' · '.join(link(r['栏目或文件'], r['网址']) for r in sources.get(c, [])) or '—'
            rows.append(f"| {city} | {page} | {node['kind']} | {c} | {len(lib.norms[c])} | {urls} | {len(lib.leads[c])} |")
        put(file, rows)
    put(Path('区县索引.md'), index)
    cities = [c for c in codes if nodes[c]['kind']=='县级市']
    count = sum(bool(lib.norms[c]) for c in cities)
    total = sum(len(lib.norms[c]) for c in cities)
    rows = ['# 全国县级市规范性文件', '', '[全国区县](区县索引.md) · [逐地统计](data/区县覆盖.csv) · [复核依据](data/规范性文件复核.csv)', '',
            f'**县级市覆盖率 {count/len(cities):.2%}**。本库区划快照共 {len(cities)} 个县级市，已有 {count} 个市的 {total} 份本级正文，含历史文件。尚有 {len(cities)-count} 个市待补正文。', '',
            '按省列出全部县级市，点市名查看本级正文、出处和检索线索。省直辖的县级市在地级地区栏显示横线。只计县级市本级，目录入口数与正文份数分列。', '',
            '苏州所辖县级市　'+' · '.join(link(nodes[c]['name'], str(location(nodes[c])/'README.md')) for c in cities if nodes[c]['parent']=='320500'), '']
    for province, cc in groups.items():
        subset = [c for c in cc if nodes[c]['kind']=='县级市']
        if not subset:
            continue
        rows += [f'## {province}（{len(subset)} 个）', '', '| 地级地区 | 县级市 | 代码 | 本级正文份数 | 官方目录入口数 |',
                 '|---|---|---|---:|---:|']
        for c in subset:
            node = nodes[c]
            parent = node['path'][1] if len(node['path']) > 2 else '—'
            page = link(node['name'], str(location(node)/'README.md'))
            rows.append(f"| {parent} | {page} | {c} | {len(lib.norms[c])} | {len(sources.get(c, []))} |")
        rows.append('')
    put(Path('县级市.md'), rows)
