"""Validate and link the text archive, separate from curated Lean records."""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit
import csv
import re


LINKED_CHANGES = frozenset({'已废止', '宣布失效', '已有修改', '延长有效期', '废止或失效'})
UNLINKED_CHANGES = frozenset({'', '原定期限届满', '原页标注期限届满', '原页标注失效'})


def read(path):
    with path.open(encoding='utf-8', newline='') as stream:
        yield from csv.DictReader(stream)


def official(url):
    u = urlsplit(url)
    return (u.scheme in ('http', 'https') and (u.hostname or '').endswith('.gov.cn')
            and not u.username and not u.password and not re.search(r'[\s|<>]', url))


def link(label, url):
    return '[{}]({})'.format(label, url.replace('(', '%28').replace(')', '%29'))


def location(node):
    return Path('地区', *node['path'])


def status_note(r):
    change = r['后续变动']
    if r['后续效力依据']:
        return ' · '+link(change, r['后续效力依据'])
    if change:
        return ' · '+change
    return ' · 历史文件' if '历史文件' in r['复核依据'] else ''


class Library:
    def __init__(self, root, nodes, children):
        self.nodes = nodes
        self.children = children
        self.rules = defaultdict(list)
        self.portals = defaultdict(list)
        self.leads = defaultdict(list)
        self.lead_totals = Counter()
        self.totals = Counter()
        self.versions = {}
        self.states = Counter()
        self.norms = defaultdict(list)
        self.norm_totals = Counter()
        self.proof = {}
        self.alternates = defaultdict(list)
        hashes, paths, leads = set(), set(), set()
        for f in sorted((root/'data/规章清单').rglob('*.csv')):
            for r in read(f):
                code, key = r['地区代码'], r['编号']
                node = nodes[code]
                if (not re.fullmatch(r'g[0-9]+|[al][0-9a-f]{15}', key) or key in self.versions or
                    code[:2] != f.stem or r['地区'] != node['name'] or
                    node['kind'] not in ('省','自治区','直辖市','地级市','自治州') or
                    not r['题名'].strip() or '|' in r['题名']):
                    raise ValueError(('规章索引错误', code, key))
                if r['来源状态'] not in ('历史版本','上游标为有效','上游标为待施行','待复核','已核公布信息'):
                    raise ValueError(('未知来源状态', key))
                path = root/location(node)/'本级/规章原文'/(key+'.txt')
                body = path.read_bytes()
                digest = sha256(body).hexdigest()
                if not body.strip() or digest != r['正文SHA256'] or digest in hashes:
                    raise ValueError(('正文摘要不符或重复', path))
                if r['补充底本'] and not r['补充底本'].startswith(('https://github.com/laubeing-droid/legal-cn-core-codices/blob/', 'https://github.com/lexifina/china-law/tree/')):
                    raise ValueError(('补充地址未审核',key))
                if key.startswith('l') and not (official(r['官方来源']) and r['上游令号'] and r['来源状态']=='已核公布信息'):
                    raise ValueError(('缺少公布出处',key))
                self.versions[key] = r
                self.states[r['来源状态']] += 1
                hashes.add(digest)
                paths.add(path)
                self.rules[code].append(r)
                self.totals[code] += 1
                if node['parent']:
                    self.totals[node['parent']] += 1
        seen = set()
        for r in read(root/'data/规范性文件复核.csv'):
            code,key = r['地区代码'],r['编号']
            node = nodes[code]
            change = r['后续变动']
            if (change not in LINKED_CHANGES and change not in UNLINKED_CHANGES
                    or bool(r['后续效力依据']) != (change in LINKED_CHANGES)):
                raise ValueError(('后续变动与依据不符',key))
            if (not re.fullmatch(r'n[0-9a-f]{15}',key) or key in self.proof or
                    key != 'n'+sha256(r['上游相对路径'].encode()).hexdigest()[:15] or
                    (r['后续效力依据'] and not official(r['后续效力依据'])) or
                    node['name'] != r['地区'] or not official(r['官方来源']) or
                    r['类别'] not in ('行政规范性文件','人大及其常委会规范性文件') or
                    not r['复核依据'] or not r['适用事项'] or r['隐私复核'] != '通过'):
                raise ValueError(('复核信息不全',key))
            p = root/location(node)/'本级/规范性文件原文'/(key+'.txt')
            body = p.read_bytes()
            digest = sha256(body).hexdigest()
            identity = code,r['题名']
            if (not body.strip() or digest != r['正文SHA256'] or digest in hashes or
                    identity in seen or r['官方来源'] in seen):
                raise ValueError(('重复或正文变化，须重新复核',key))
            hashes.add(digest)
            paths.add(p)
            seen.update([identity,r['官方来源']])
            self.norms[code].append(r)
            self.proof[key] = r
            while code:
                self.norm_totals[code] += 1
                code = nodes[code]['parent']
        # A second official copy is preserved and verified, but counted with its primary edition.
        copies = root/'data/同版来源.csv'
        for r in read(copies) if copies.exists() else ():
            key, primary, code = r['编号'], r['主件编号'], r['地区代码']
            record = self.proof.get(primary)
            if (not record or code != record['地区代码'] or r['地区'] != record['地区']
                    or r['类别'] != record['类别'] or not r['文号'] or not r['比对说明']
                    or not r['复核依据'] or not r['题名'] or r['隐私复核'] != '通过'
                    or key != 'n'+sha256(r['上游相对路径'].encode()).hexdigest()[:15]
                    or not official(r['官方来源']) or r['官方来源'] in seen
                    or (r['后续变动'] and r['后续变动'] != record['后续变动'])
                    or (r['后续效力依据'] and not official(r['后续效力依据']))):
                raise ValueError(('同版来源与主件不符',key))
            p = root/location(nodes[code])/'本级/规范性文件原文'/(key+'.txt')
            digest = sha256(p.read_bytes()).hexdigest()
            if key in self.proof or p in paths or digest != r['正文SHA256'] or digest in hashes:
                raise ValueError(('同版文本重复或内容变化',key))
            paths.add(p)
            hashes.add(digest)
            seen.add(r['官方来源'])
            self.alternates[primary].append(r)
        if paths != set((root/'地区').rglob('*.txt')):
            raise ValueError('存在未登记的文本')
        for r in read(root/'data/地区检索入口.csv'):
            code = r['地区代码']
            if nodes[code]['level'] != 1 or r['地区'] != nodes[code]['name'] or not official(r['链接']):
                raise ValueError(('地区入口不符',code))
            self.portals[code].append(r)
        for r in read(root/'data/官方线索.csv'):
            code, url = r['地区代码'], r['来源']
            key = code, r['制定机关'], r['题名']
            if (key in leads or r['地区'] != nodes[code]['name'] or not official(url)
                    or not r['依据及限制'] or not all(key)):
                raise ValueError(('来源线索有误',key))
            if r['关联正文']:
                ref = self.versions[r['关联正文']]
                if (ref['地区代码'],ref['题名']) != (code, r['题名']):
                    raise ValueError(('线索与正文不符',key))
            leads.add(key)
            self.leads[code].append(r)
            while code:
                self.lead_totals[code] += 1
                code = nodes[code]['parent']

    def ratio(self, code):
        places = [k for k in self.children[code] if self.nodes[k]['kind'] in ('地级市','自治州')]
        return f"{sum(bool(self.rules[k]) for k in places)} / {len(places)}" if places else '—'

    def overview(self, totals, stats):
        rows = ['# 按地区查阅', '', '[首页](../README.md) · [市州与基层线索](../线索.md) · [Lean 模型](../CATALOG.md) · [资料来源](../SOURCES.md)', '',
                '点地区名查看下辖单位和本级文件。点本级件数打开该省、自治区或直辖市政府的规章目录。', '',
                '规章文本按版本计，包含历史版本和待复核文本。市州覆盖只计算已有本地文本的地级市和自治州。地级单位数还包括地区、盟。模型按已核验选定条款的文件数计，含下级，排除待复核模型。', '',
                '[其他规范性文件正文](../规范性文件.md)单列，按发文机关所在地区汇总。市州覆盖列只统计规章。','',
                '| 省级地区 | 省本级规章 | 全省规章文本 | 有规章的市州 | 其他规范性文件 | 地级 | 县级 | 乡级目录 | Lean 模型 |',
                '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
        for k in self.children['']:
            name = self.nodes[k]['name']
            root = name+'/'
            rows.append(f"| [{name}]({root}README.md) | [{len(self.rules[k])}]({root}本级/规章目录.md) | {self.totals[k]} | {self.ratio(k)} | {self.norm_totals[k]} | {stats[name,2]} | {stats[name,3]} | {stats[name,4]} | {totals[k]} |")
        return rows

    def listing(self, code, models):
        node = self.nodes[code]
        home = '../'*(len(node['path'])+2)
        models_by_name = {d['title']:d['id'] for d in models if d['kind']=='地方政府规章' and not d.get('review')}
        rows = ['# '+node['name']+'人民政府规章文本', '', f"[返回地区](../README.md) · [资料来源与限制]({home}SOURCES.md) · [分省清单]({home}data/规章清单/{code[:2]}.csv)", '',
                f"共 {len(self.rules[code])} 份。点击题名阅读本地文本。状态沿用上游记录，查阅现行规定请核对政府公报、修订及废止决定。", '',
                '| 题名与本地文本 | 上游日期 | 来源状态 | 出处 | 复核提示及关联模型 |',
                '|---|---|---|---|---|']
        if any(r['编号'].startswith('l') for r in self.rules[code]):
            rows[2] += f" · [增补来源]({home}data/规章清单/增补/{code[:2]}.csv)"
        for r in self.rules[code]:
            key, title = r['编号'], r['题名']
            urls = []
            if official(r['官方来源']):
                urls.append(link('官网', r['官方来源']))
            if r['补充底本']:
                urls.append(link('补充', r['补充底本']))
            note = r['复核提示']
            if title in models_by_name and r['来源状态'] != '历史版本':
                note = (note+' '+link('选定条款模型', models_by_name[title]+'.md')).strip()
            rows.append(f"| [{title}](规章原文/{key}.txt) | {r['上游日期'] or '—'} | {r['来源状态']} | {' · '.join(urls) or '见清单'} | {note} |")
        return rows

    def append_local(self, code, row):
        if self.rules[code]:
            row.extend([f"**[本级规章文本 {len(self.rules[code])} 份](本级/规章目录.md)**　含历史版本及待复核项，状态见目录。",''])
        if self.portals[code]:
            row.extend(['检索入口　'+' · '.join(link(r['栏目'],r['链接']) for r in self.portals[code]),''])
        if self.norms[code]:
            row.extend(['## 本级其他规范性文件正文','','按制发地区归属。核对依据、机关及限制见全国规范性文件清单。',''])
            for r in self.norms[code]:
                status = status_note(r)
                row.append('- '+link(r['题名'],'本级/规范性文件原文/'+r['编号']+'.txt')+' · '+link('官网',r['官方来源'])+status)
                for alt in self.alternates.get(r['编号'], ()):
                    row.append('  - '+link('同版文本','本级/规范性文件原文/'+alt['编号']+'.txt')+' · '+link('另一出处',alt['官方来源'])+' · '+alt['比对说明'])
            row.append('')
        if self.leads[code]:
            row.extend(['## 官方来源线索', '', '下列链接供核对制定机关、文件类别、时效及正文使用。线索不计入文本或模型数量。',''])
            for r in self.leads[code]:
                ref = r['关联正文']
                extra = f" · [已关联文本](本级/规章原文/{ref}.txt)" if ref else ''
                row.extend(['- '+link(r['题名'], r['来源'])+extra, '  - '+' · '.join(filter(None,[r['制定机关'], r['文号'],r['日期线索'],r['文种线索']])), '  - '+r['依据及限制']])
            row.append('')

    def normative(self):
        counts = Counter(self.nodes[k]['level'] for k,v in self.norms.items() for r in v)
        rows = ['# 其他规范性文件正文', '', '[首页](README.md) · [地区索引](地区/README.md) · [复核记录](data/规范性文件复核.csv) · [资料来源](SOURCES.md)', '',
                f"共 {len(self.proof)} 份，地级 {counts[2]} 份、县级 {counts[3]} 份、乡镇和街道 {counts[4]} 份。按制定机关地区归档。点击题名查看本地文本。", '',
                '本批核对了正式文件的来源、类别与内容，并筛查个人信息。上游文本可能压缩换行或脱离公报版式。入库不代表当前有效，也不表示整份已完成形式化。', '',
                '点击状态链接可查看废止、宣布失效、修改或延期的依据。“废止或失效”表示官方清理表合并列示，未逐件区分。“原页标注失效”仅转述官方原文页的效力标注。“原定期限届满”仅表示已过文本载明的期限，续期或重新公布情况须另查。原件保留发布时的文字。', '']
        if self.alternates:
            total = sum(map(len,self.alternates.values()))
            rows += [f'另有 {total} 份[同版来源](data/同版来源.csv)。同一机关同一文号的不同发布文本经逐项比对后只计一次，保留各自的出处和原文。','']
        for level,title in [(4,'乡镇与街道'),(3,'县级'),(2,'地级')]:
            rows += ['## '+title,'','| 地区 | 类别 | 题名与正文 | 适用事项 | 出处 |','|---|---|---|---|---|']
            for code in sorted(self.norms):
                n = self.nodes[code]
                if n['level'] != level:continue
                for r in self.norms[code]:
                    p = location(n)
                    place = link(' / '.join(n['path']),str(p/'README.md'))
                    body = link(r['题名'],str(p/'本级/规范性文件原文'/(r['编号']+'.txt')))
                    status = status_note(r)
                    for alt in self.alternates.get(r['编号'], ()):
                        status += ' · '+link('同版文本',str(p/'本级/规范性文件原文'/(alt['编号']+'.txt')))+' · '+link('另一出处',alt['官方来源'])
                    rows.append(f"| {place} | {r['类别']} | {body} | {r['适用事项']} | {link('官网',r['官方来源'])}{status} |")
            rows.append('')
        return rows

    def references(self):
        rows = ['# 官方来源线索', '', '[首页](README.md) · [地区索引](地区/README.md) · [结构化清单](data/官方线索.csv)', '',
                '以下按制定机关地区归档。原始材料有政府令、正文、目录、转载或发布通报等。点地名查看出处说明和待核事项。文种仅作检索线索，须另核权限、版本、效力及反复适用性。', '',
                '只列链接的文件不计入正文数或模型数。与已有文本同一件的只作关联。', '']
        for title, match in [
            ('尚无规章文本的地级市和自治州',lambda n,c: n['kind'] in ('地级市','自治州') and not self.rules[c]),
            ('地区、盟的文件线索',lambda n,c:n['kind'] in ('地区','盟')),
            ('县、区、乡镇和街道',lambda n,c:n['level']>=3),
            ('其他关联出处',lambda n,c:n['level']<=2 and bool(self.rules[c]))]:
            selected = [(c,r) for c in sorted(self.leads) if match(self.nodes[c],c) for r in self.leads[c]]
            if not selected: continue
            rows.extend([f"## {title}（{len(selected)} 条）",'','| 地区 | 文种线索 | 官方页面 |','|---|---|---|'])
            for c,r in selected:
                n = self.nodes[c]
                place = link(' / '.join(n['path']),str(location(n)/'README.md'))
                rows.append(f"| {place} | {r['文种线索']} | {link(r['题名'],r['来源'])} |")
            rows.append('')
        return rows
