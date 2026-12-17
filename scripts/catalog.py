"""Rebuild the regional index from one record per instrument and edition."""
from pathlib import Path
from collections import defaultdict, Counter
from datetime import date
from urllib.parse import urlparse
import csv, json, re, unicodedata, argparse, subprocess, tempfile
if __package__:
    from .library import Library
    from .counties import directories, add_sources, county_pages
else:
    from library import Library
    from counties import directories, add_sources, county_pages

ROOT = Path(__file__).resolve().parents[1]
FIELDS = set("id area issuer title number kind date article url status rule limit module theorems".split())
KINDS = ("地方政府规章", "行政规范性文件", "人大及其常委会规范性文件")
LEVELS = {1: "省级", 2: "地级", 3: "县级", 4: "乡级目录"}
PENDING = "待复核"


def norm(s):
    return re.sub(r'[\s《》〈〉〔〕【】\[\]（）()]', '', unicodedata.normalize("NFKC", s))


def regions():
    nodes, names, children = {}, {}, defaultdict(list)
    for file in sorted((ROOT/'data/areas').glob('*.csv')):
        with file.open(encoding='utf-8') as stream:
            for r in csv.DictReader(stream):
                code, parent, lvl, tag, name = (r[k] for k in ("代码", "上级代码", "目录层次", "类别", "名称"))
                level = int(lvl)
                if not (code.isdigit() and code[:2] == file.stem and len(code) == (9 if level == 4 else 6)):
                    raise ValueError(code)
                if not name or name in ('.','..') or '/' in name or '|' in name:
                    raise ValueError(name)
                if (level == 1 and parent) or (level != 1 and
                    (parent not in nodes or nodes[parent]['level'] >= level or parent[:2] != code[:2])):
                    raise ValueError((parent, code))
                path = (nodes[parent]["path"] if parent else ()) + (name,)
                if code in nodes or path in names:
                    raise ValueError(path)
                names[path] = code
                nodes[code] = dict(name=name, level=level, kind=tag, path=path, parent=parent)
                children[parent].append(code)
    counts = Counter(x['level'] for x in nodes.values())
    if counts != {1:31, 2:333, 3:2847, 4:38723}:
        raise ValueError(counts)
    return nodes, names, children


def read_records():
    return [r for f in sorted((ROOT/'data').glob('*.json'))
            for r in json.loads(f.read_text(encoding='utf-8'))]


def check_records(docs, nodes, names, against=None):
    old, seen, refs = set(), set(), set()
    if against:
        with Path(against).open(encoding="utf-8-sig", newline="") as file:
            rows = list(csv.DictReader(file))
            old = {norm(row['法规']) for row in rows}
        if not old:
            raise ValueError("旧库清单为空")
        print(f"比对旧库 {len(rows):,} 条目录记录")
    for d in docs:
        if not FIELDS <= set(d) <= FIELDS | {'review', 'dateNote'}:
            raise ValueError(d.get('id'))
        if any(not isinstance(d[k], str) or not d[k].strip() for k in FIELDS - {'area','theorems'}):
            raise ValueError(d['id'])
        if d.get('review') not in (None, PENDING):
            raise ValueError(d['id'])
        date.fromisoformat(d['date'])
        u = urlparse(d['url'])
        if u.scheme != 'https' or not (u.hostname or '').endswith(('.gov.cn', '.rd.gov.cn', '.org.cn', '.人大.cn')):
            raise ValueError(d['url'])
        if not re.fullmatch(r"[a-z][a-z0-9-]*", d['id']) or not re.fullmatch(r'[A-Z][a-zA-Z]+', d['module']):
            raise ValueError(d['id'])
        path = tuple(d['area'])
        if path not in names:
            raise ValueError(f"无此区划路径 {path}")
        node = nodes[names[path]]
        if d['kind'] not in KINDS:
            raise ValueError(f"分库范围以外 {d['kind']}")
        if d['kind'] == KINDS[0] and (node['kind'] not in ('省','自治区','直辖市','地级市','自治州')
                                      or d['issuer'] != node['name'] + "人民政府"):
            raise ValueError(f"请核查规章制定机关 {d['issuer']}")
        if d['kind'] == KINDS[2] and not any(t in d['issuer'] for t in ('人大','人民代表大会')):
            raise ValueError(d['issuer'])
        if d['kind'] == KINDS[1] and ('人民代表大会' in d['issuer'] or '人大常委会' in d['issuer']):
            raise ValueError(d['issuer'])
        titles = [d['title']] + re.findall("《([^《》]+)》", d['title'] + d['article'])
        for title in titles:
            if norm(title) in old:
                raise ValueError(f"与地方性法规库同名，请先核对文种和版本 {title}")
        keys = [('id',d['id']), ('文号',norm(d['issuer']),norm(d['number'])),
                ('版本',norm(d['issuer']),norm(d['title']),d['date']),
                ('页面',u.hostname,u.path,u.query)]
        for key in keys:
            if key in seen:
                raise ValueError(f"重复登记 {key}")
            seen.add(key)
        if not isinstance(d['theorems'],list) or not d['theorems']:
            raise ValueError(d['id'])
        for th in d['theorems']:
            key = (d['module'], th)
            if not re.fullmatch('[a-zA-Z][a-zA-Z0-9_]*',th) or key in refs:
                raise ValueError(key)
            refs.add(key)
    lines = {}
    entry = (ROOT/"LocalRules.lean").read_text(encoding='utf-8')
    for p in sorted((ROOT/'LocalRules').glob('*.lean')):
        src = p.read_text(encoding="utf-8")
        if f"import LocalRules.{p.stem}\n" not in entry or f"namespace LocalRules.{p.stem}" not in src:
            raise ValueError(p)
        if re.search(r'\b(axiom|sorry|admit|native_decide)\b', src):
            raise ValueError(f"不接受未核验声明 {p}")
        for n, line in enumerate(src.splitlines(),1):
            m = re.match(r'^theorem\s+(\w+)', line)
            if m:
                lines[p.stem,m[1]] = n
    if set(lines) != refs:
        raise ValueError(f"文件与定理登记不一致 {set(lines)^refs}")
    return lines


def check_lean(lines):
    subprocess.run(["lake", "build"], cwd=ROOT, check=True)
    with tempfile.TemporaryDirectory() as tmp:
        test = Path(tmp) / "Audit.lean"
        test.write_text("import LocalRules\n" + "".join(
            f"#print axioms LocalRules.{mod}.{th}\n" for mod,th in sorted(lines)), encoding='utf-8')
        report = subprocess.check_output(["lake","env","lean",str(test)], cwd=ROOT, text=True)
        for name in re.findall(r"depends on axioms:\s*\[([^\]]+)\]",report):
            bad = {x.strip() for x in name.split(',')} - {'propext','Classical.choice','Quot.sound'}
            if bad:
                raise ValueError(f"额外依赖 {bad}")
        if report.count("does not depend on any axioms") + report.count("depends on axioms:") != len(lines):
            raise ValueError(report)
    print(f"通过 Lean 编译与 {len(lines)} 项定理依赖检查")


def render(nodes, names, children, docs, lines):
    library = Library(ROOT, nodes, children)
    local, totals = defaultdict(list), Counter()
    files = {}
    def put(p, rows):
        files[p] = "\n".join(rows).rstrip()+"\n"
    def location(code):
        return Path('地区',*nodes[code]['path'])
    def detail(d):
        return Path('地区',*d['area'],'本级',d['id']+'.md')
    def label(d):
        return ('【待复核】' if d.get('review') else '') + d['number']
    for d in docs:
        code = names[tuple(d['area'])]
        local[code].append(d)
        while code:
            if not d.get('review'):
                totals[code] += 1
            code = nodes[code]['parent']
    ordered = sorted(docs, key=lambda d: (bool(d.get('review')),names[tuple(d['area'])],d['id']))
    active = [d for d in ordered if not d.get('review')]
    pending = len(docs)-len(active)
    listing = ["# 已建模的文件与条款", "", "[首页](README.md) · [规章文本与地区目录](地区/README.md) · [收录口径](SCOPE.md)", "",
        f"已建模 **{len(active)} 件**，对应 **{sum(len(d['theorems']) for d in active)} 项定理**。另有 {pending} 件待复核，单列在表末。每件只核验所示规则。", "",
        "| 制定地区 | 类别 | 文号与模型 | 条款 | 官网 |","|---|---|---|---|---|"]
    for d in ordered:
        mod = d["module"]
        p = detail(d)
        home = "../"*len(p.parent.parts)
        listing.append(f"| {' / '.join(d['area'])} | {d['kind']} | [{label(d)}]({p}) | {d['article']} | [原文]({d['url']}) |")
        row = ["# "+d['title'], "", f"[{' / '.join(d['area'])}](../README.md) · [文件清单]({home}CATALOG.md) · [官方页面]({d['url']})", ""]
        if d.get('review'):
            row += ["> **来源待复核**　以下为试验模型，暂不计入已收录数量。",""]
        row += ["| 项目 | 内容 |","|---|---|",f"| 制定机关 | {d['issuer']} |",f"| 类别 | {d['kind']} |",
                f"| 文号 | {d['number']} |",f"| {d.get('dateNote','文件日期')} | {d['date']} |",
                f"| 位置 | {d['article']} |","",d['status'],"","## 条款如何进入模型","",d['rule'],"",d['limit'],"","## Lean 证明",""]
        for th in d['theorems']:
            row.append(f"- [{th}]({home}LocalRules/{mod}.lean#L{lines[mod,th]})")
        put(p,row)
    put(Path('CATALOG.md'),listing)
    stats = Counter((n['path'][0], n['level']) for n in nodes.values())
    put(Path('地区/README.md'),library.overview(totals, stats))
    put(Path('线索.md'),library.references())
    put(Path('规范性文件.md'),library.normative())
    sources = directories(ROOT, nodes)
    county_pages(nodes, library, sources, put)
    for code,node in nodes.items():
        if node['level']==4 and not local[code] and not library.leads[code] and not library.norms[code]:
            continue
        nameset = node['path']
        path = location(code)
        root = "../"*len(path.parts)
        row = ["# " + " / ".join(nameset), "", f"[上级目录](../README.md) · [全国索引]({root}地区/README.md) · [Lean 模型]({root}CATALOG.md)", "",
               f"{LEVELS[node['level']]} · {node['kind']} · {code}",""]
        library.append_local(code, row)
        add_sources(row, sources.get(code))
        if library.rules[code]:
            put(path/'本级/规章目录.md',library.listing(code, local[code]))
        if local[code]:
            row += ["## 本级条款模型", ""]
            for d in sorted(local[code],key=lambda d:d['id']):
                row += [f"- [{label(d)}](本级/{d['id']}.md)　{d['title']}（{d['kind']}）"]
            row.append("")
        elif sources.get(code) and not library.norms[code]:
            row += ["本级正文待补。",""]
        elif not library.leads[code] and not library.rules[code] and not library.norms[code]:
            row += ["本级暂未登记文件。",""]
        if children[code]:
            prov = node['level']==1
            row += ["| 地名 | 类别 | 代码 | "+("规章文本 | " if prov else "")+"其他规范性文件（含下级） | 线索（含下级） | Lean 模型（含下级） |",
                    "|---|---|---|"+("---:|" if prov else "")+"---:|---:|---:|"]
            for k in children[code]:
                ch, name = nodes[k], nodes[k]['name']
                link = f"[{name}]({name}/README.md)" if ch['level']<4 or local[k] or library.leads[k] or library.norms[k] else name
                if local[k] and not totals[k]:
                    link += "（待复核）"
                count = f"[{library.totals[k]}]({name}/本级/规章目录.md)" if library.totals[k] else "—"
                cell = (count+" | ") if prov else ""
                row.append(f"| {link} | {ch['kind']} | {k} | {cell}{library.norm_totals[k]} | {library.lead_totals[k]} | {totals[k]} |")
        put(path/'README.md',row)
    return files


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--check',action='store_true', help='只核对，不更新页面')
    ap.add_argument('--verify',action='store_true', help='运行 Lean 构建及定理依赖检查')
    ap.add_argument('--against',type=Path, help='旧库 data/inventory.csv 的路径')
    ap.add_argument('--find',help='按地名、路径片段或区划代码查找')
    args=ap.parse_args()
    nodes,names,children=regions()
    if args.find:
        for code,n in nodes.items():
            if args.find in '/'.join(n['path']) or args.find==code:
                print(code,n['kind'],'/'.join(n['path']))
        return
    docs=read_records()
    lines=check_records(docs,nodes,names,args.against)
    pages=render(nodes,names,children,docs,lines)
    for path,body in pages.items():
        file=ROOT/path
        if not file.exists() or file.read_text(encoding='utf-8')!=body:
            if args.check:
                raise ValueError(f"页面需更新 {path}")
            file.parent.mkdir(parents=True,exist_ok=True)
            file.write_text(body,encoding='utf-8')
    extra={p.relative_to(ROOT) for p in (ROOT/'地区').rglob('*.md')}-set(pages)
    if extra:
        raise ValueError(f"请核对目录中的未登记文件 {extra}")
    print(f"区划 {len(names):,} 个，文件 {len(docs)} 件（待复核 {sum(bool(d.get('review')) for d in docs)} 件），定理 {len(lines)} 项，页面 {len(pages):,} 个")
    if args.verify:
        check_lean(lines)


if __name__ == '__main__':
    main()
