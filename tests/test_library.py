import unittest
from collections import Counter
from scripts.catalog import ROOT, regions
from scripts.library import Library, official, read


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
        self.assertEqual(Counter(self.nodes[r['地区代码']]['level'] for r in self.lib.proof.values()),
                         {2:15,3:43,4:29})
        self.assertEqual(self.lib.norm_totals[''],0)
        self.assertEqual(sum(self.lib.norm_totals[k] for k in self.children['']),len(self.lib.proof))
        self.assertEqual(len(self.lib.proof),87)
        self.assertTrue(self.lib.proof['nedb8cd3d36b4f4d']['后续效力依据'])
        self.assertTrue(all('通过'==r['隐私复核'] for r in self.lib.proof.values()))

    def test_quarantine(self):
        held = list(read(ROOT/'data/规章排重与错配.csv'))
        self.assertEqual(len(held),6)
        for r in held:
            self.assertNotIn(r['来源编号'],self.lib.versions)
            self.assertIn(r['正文实际对应记录'],self.lib.versions)

    def test_source_validation(self):
        self.assertTrue(official('https://www.gov.cn/zhengce/'))
        for bad in ['http://www.gov.cn.example.org/', 'https://example.org@www.gov.cn',
                    'http://127.0.0.1/', 'file:///data', 'javascript:void(0)']:
            self.assertFalse(official(bad))
