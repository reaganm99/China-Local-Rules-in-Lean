import unittest
import re
from collections import Counter
from scripts.catalog import ROOT, regions
from scripts.library import Library, official, read, status_note
from scripts.counties import directories


class TestArchive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nodes, cls.paths, cls.children = regions()
        cls.lib = Library(ROOT, cls.nodes, cls.children)

    def test_release_counts(self):
        self.assertEqual(self.lib.states, Counter({'上游标为有效':7597, '历史版本':32, '上游标为待施行':1, '待复核':288, '已核公布信息':2}))
        self.assertEqual(sum(int(r['条文记录数'] or 0) for r in self.lib.versions.values()), 245874)
        self.assertEqual(sum(len(self.lib.rules[k]) for k in self.children['']), 4065)
        self.assertEqual(sum(self.lib.totals[k] for k in self.children['']), 7920)
        self.assertEqual(set(self.lib.portals), set(self.children['']))

    def test_coverage_has_evidence(self):
        cities = [k for k,n in self.nodes.items() if n['kind'] in ('地级市','自治州')]
        self.assertEqual(len(cities), 323)
        self.assertEqual(sum(bool(self.lib.rules[c]) for c in cities), 276)
        for k,n in self.nodes.items():
            if n['level']==1:
                self.assertTrue(self.lib.rules[k])
            if n['level']==2:
                self.assertTrue(self.lib.rules[k] or self.lib.leads[k] or self.lib.norms[k], k)
            if n['level']>2 or n['kind'] in ('地区','盟'):
                self.assertFalse(self.lib.rules[k], k)

    def test_reviewed_files(self):
        levels = Counter(self.nodes[r['地区代码']]['level'] for r in self.lib.proof.values())
        self.assertEqual(set(levels), {2,3,4})
        self.assertEqual((levels[2], levels[4]), (15,29))
        self.assertGreaterEqual(levels[3],112)
        self.assertEqual(self.lib.norm_totals[''],0)
        self.assertEqual(sum(self.lib.norm_totals[k] for k in self.children['']),len(self.lib.proof))
        self.assertEqual(len(self.lib.proof), sum(1 for _ in read(ROOT/'data/规范性文件复核.csv')))
        self.assertTrue(self.lib.proof['nedb8cd3d36b4f4d']['后续效力依据'])
        self.assertTrue(all('通过'==r['隐私复核'] for r in self.lib.proof.values()))

    def test_alternate_editions(self):
        copies = list(read(ROOT/'data/同版来源.csv'))
        self.assertTrue(copies)
        self.assertEqual(sum(map(len,self.lib.alternates.values())), len(copies))
        for row in copies:
            primary = self.lib.proof[row['主件编号']]
            self.assertEqual(primary['地区代码'], row['地区代码'])
            self.assertNotIn(row['编号'], self.lib.proof)
            self.assertNotEqual(primary['正文SHA256'], row['正文SHA256'])
            self.assertIn(row, self.lib.alternates[primary['编号']])

    def test_counties(self):
        records = list(read(ROOT/'data/区县覆盖.csv'))
        codes = {k for k,n in self.nodes.items() if n['level']==3}
        self.assertEqual({r['地区代码'] for r in records}, codes)
        self.assertEqual(len(records), len(codes))
        self.assertEqual(sum(r['类别']=='市辖区' for r in records), 976)
        sources = directories(ROOT, self.nodes)
        for r in records:
            c = r['地区代码']
            self.assertEqual(int(r['本级复核正文数']), len(self.lib.norms[c]))
            self.assertEqual(int(r['官方目录入口数']), len(sources.get(c, [])))
            self.assertEqual(int(r['具名线索数']), len(self.lib.leads[c]))
            self.assertEqual(self.nodes[c]['name'], r['县级地区'])
            self.assertTrue((ROOT/r['地区页面']).is_file())
        self.assertGreaterEqual(sum(bool(self.lib.norms[c]) for c in codes), 111)
        self.assertEqual(len(list((ROOT/'区县目录').glob('*.md'))),31)

    def test_county_coverage_rates(self):
        records = list(read(ROOT/'data/区县覆盖.csv'))
        index = (ROOT/'区县索引.md').read_text(encoding='utf-8')
        for label in ['**全国**', *sorted({r['类别'] for r in records})]:
            subset = [r for r in records if label == '**全国**' or r['类别'] == label]
            count = sum(int(r['本级复核正文数']) > 0 for r in subset)
            pct = f'{count/len(subset):.2%}'
            self.assertIn(f'| {label} | {len(subset):,} | {count:,} | {pct} |', index)
            if label == '**全国**':
                self.assertIn(f'**地区覆盖率 {pct}**', index)
            if label == '县级市':
                self.assertIn(f'**县级市覆盖率 {pct}**', (ROOT/'县级市.md').read_text(encoding='utf-8'))

    def test_quarantine(self):
        held = list(read(ROOT/'data/规章排重与错配.csv'))
        self.assertEqual(len(held),6)
        for r in held:
            self.assertNotIn(r['来源编号'],self.lib.versions)
            self.assertIn(r['正文实际对应记录'],self.lib.versions)

    def test_county_cities(self):
        cities = {c for c, n in self.nodes.items() if n['kind']=='县级市'}
        self.assertEqual(len(cities),398)
        page = (ROOT/'县级市.md').read_text(encoding='utf-8')
        indexed = re.findall(r'\| (\d{6}) \|', page)
        self.assertCountEqual(indexed, cities)
        for city in ['昆山市','太仓市','张家港市','常熟市']:
            c = self.paths[('江苏省','苏州市',city)]
            self.assertIn(c, cities)
            self.assertTrue(self.lib.norms[c])

    def test_later_decisions(self):
        for key, label in [('nedb8cd3d36b4f4d','已废止'), ('n35c7d8b24b82c80','宣布失效'),
                           ('n0d77075a7ab0969','已有修改')]:
            row = self.lib.proof[key]
            self.assertTrue(official(row['后续效力依据']))
            self.assertIn(f"[{label}]({row['后续效力依据']})", status_note(row))
        self.assertIn('原定期限届满',status_note(self.lib.proof['nef78409221fa742']))

    def test_original_source_status(self):
        for key in ('n5cdb6aeaa836ab2', 'nea97ae48d992c94'):
            row = self.lib.proof[key]
            self.assertEqual(status_note(row), ' · 原页标注失效')
            self.assertTrue(official(row['官方来源']))
            self.assertFalse(row['后续效力依据'])

    def test_county_status_distinctions(self):
        for key, label in [('na15a94c056d3efb', '废止或失效'),
                           ('nf8f7f01513a8f76', '延长有效期'),
                           ('n84ab0f1b9cbb57a', '延长有效期')]:
            row = self.lib.proof[key]
            self.assertEqual(row['后续变动'], label)
            self.assertTrue(official(row['后续效力依据']))
            self.assertIn(f"[{label}]({row['后续效力依据']})", status_note(row))

    def test_source_validation(self):
        self.assertTrue(official('https://www.gov.cn/zhengce/'))
        for bad in ['http://www.gov.cn.example.org/', 'https://example.org@www.gov.cn',
                    'http://127.0.0.1/', 'file:///data', 'javascript:void(0)']:
            self.assertFalse(official(bad))
