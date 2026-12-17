import copy
import csv
import re
import tempfile
import unittest
from pathlib import Path
from scripts import catalog as c


class TestRegistry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nodes, cls.names, cls.children = c.regions()
        cls.records = c.read_records()

    def checked(self, extra, old=None):
        return c.check_records(self.records + [extra], self.nodes, self.names, old)

    def test_paths(self):
        for parts in ["上海市/黄浦区/老西门街道", "江苏省/苏州市/吴江区/同里镇",
                      "海南省/定安县", "广东省/东莞市/长安镇", "福建省/三明市/沙县区/郑湖乡"]:
            self.assertIn(tuple(parts.split('/')), self.names)

    def test_refuse_duplicate(self):
        row = copy.deepcopy(self.records[0])
        row.update(id='copy-test', url='https://www.beijing.gov.cn/source2')
        row['number'] = " " + row['number'].replace('〔','[').replace('〕',']')
        with self.assertRaisesRegex(ValueError,'重复登记.*文号'):
            self.checked(row)

    def test_county_cannot_be_rule_maker(self):
        row = next(d for d in self.records if d['id'].startswith('wj-'))
        with self.assertRaisesRegex(ValueError,'规章制定机关'):
            self.checked(dict(row, kind="地方政府规章"))

    def test_local_legislation_goes_elsewhere(self):
        with self.assertRaisesRegex(ValueError,'分库范围以外'):
            self.checked(dict(self.records[0],kind='地方性法规'))

    def test_cross_repository_overlap(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'inventory.csv'
            with path.open("w",newline="",encoding="utf-8") as out:
                csv.writer(out).writerows([["法规"],["苏州市供水条例"]])
            with self.assertRaisesRegex(ValueError,'与地方性法规库同名'):
                self.checked(dict(self.records[0], article='附件《苏州市供水条例》第一条'), path)

    def test_markdown_links(self):
        files = (list((c.ROOT/'地区').rglob("*.md")) + list(c.ROOT.glob("*.md"))
                 + list((c.ROOT/'区县目录').glob("*.md")))
        for doc in files:
            for target in re.findall(r'\]\(([^)]+)\)', doc.read_text(encoding="utf-8")):
                link = target.split("#",1)[0]
                if link and not link.startswith(("https://","http://")):
                    self.assertTrue((doc.parent/link).exists(), (doc,link))

    def test_counts_exclude_pending(self):
        lines=c.check_records(self.records,self.nodes,self.names)
        pages=c.render(self.nodes,self.names,self.children,self.records,lines)
        active=[d for d in self.records if not d.get("review")]
        self.assertIn(f"**{len(active)} 件**", pages[Path("CATALOG.md")])
        for item in self.records:
            page=pages[Path("地区",*item['area'],"本级",item['id']+".md")]
            self.assertEqual('来源待复核' in page, bool(item.get('review')))


if __name__ == "__main__":
    unittest.main()
