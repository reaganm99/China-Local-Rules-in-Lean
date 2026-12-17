"""Make a portable archive with human-readable filenames and verify its contents."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import csv
from hashlib import sha256
import io
import re
import argparse

if __package__:
    from .catalog import regions, ROOT
    from .library import Library
else:
    from catalog import regions, ROOT
    from library import Library


def title_component(title):
    clean = re.sub(r'[\\/:*?"<>\x00-\x1f|]', '－', title).strip(' .')
    if len(clean.encode()) > 165:
        clean = clean.encode()[:160].decode(errors='ignore')+'…'
    return clean


def put(z, name, data):
    from zipfile import ZipInfo
    item = ZipInfo(name, (2026, 12, 18, 0, 0, 0))
    item.compress_type = ZIP_DEFLATED
    item.external_attr = 0o100644 << 16
    z.writestr(item, data, compresslevel=7)


def pack(target):
    nodes, _, children = regions()
    library = Library(ROOT, nodes, children)
    listing = io.StringIO()
    out = csv.writer(listing, lineterminator='\n')
    out.writerow('省级地区 市州 题名 来源状态 上游日期 编号 文件路径 官方来源 补充底本 复核提示 正文SHA256'.split())
    names = {}
    with ZipFile(target, 'x', compression=ZIP_DEFLATED) as z:
        for k,r in library.versions.items():
            place = nodes[r['地区代码']]['path']
            f = ROOT.joinpath('地区', *place, '本级', '规章原文', k+'.txt')
            name = '/'.join((*place,'本级',title_component(r['题名'])+' ['+k+'].txt'))
            if name in names:
                raise ValueError(name)
            put(z, name, f.read_bytes())
            names[name] = r['正文SHA256']
            out.writerow([place[0],place[1] if len(place)>1 else '',r['题名'],r['来源状态'],r['上游日期'],
                          k,name,r['官方来源'],r['补充底本'],r['复核提示'],names[name]])
        put(z, '全部规章索引.csv', listing.getvalue().encode('utf-8-sig'))
        put(z, '来源及改动说明.md', (ROOT/'SOURCES.md').read_bytes())
        put(z, '隔离清单.csv', (ROOT/'data/规章排重与错配.csv').read_text(encoding='utf-8').encode('utf-8-sig'))
        put(z, '先读我.md', ('# 地方政府规章离线文本\n\n'
             '打开“全部规章索引.csv”，可按地区、题名、状态或编号查找正文。每份正文保留与公开库一致的编号和 SHA-256。'
             '文件名过长时省略部分题名，完整题名见索引。解压后按地区进入“本级”文件夹。\n\n'
             '此包仅含已保存的规章文本及说明，不含只有链接的文件。历史版本、补充来源、日期缺失、条号异常或题注缺失均须回查。'
             '来源说明中的相对链接对应公开库目录。\n\n'
             '[项目与最新清单](https://github.com/reaganm99/China-Local-Rules-in-Lean)\n').encode())
    with ZipFile(target) as z:
        assert len(z.infolist())==len(names)+4
        for path,expected in names.items():
            if sha256(z.read(path)).hexdigest()!=expected:
                raise ValueError(path)
    digest = sha256(target.read_bytes()).hexdigest()
    target.with_suffix(target.suffix+'.sha256').write_text(digest+'  '+target.name+'\n',encoding='utf-8')
    print('已逐份核对',len(names),'份正文',target.stat().st_size,'字节',digest)


if __name__=='__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('target',type=Path)
    pack(ap.parse_args().target)
