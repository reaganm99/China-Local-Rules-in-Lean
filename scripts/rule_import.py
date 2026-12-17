"""Extract local government rules from pinned public snapshots. Never execute source code.

Run with --database .../law_data.db --supplement .../alt.tar.gz --against .../inventory.csv.
The SQLite file must be decompressed first. No network connections are made here.
"""
import argparse
import csv
import hashlib
import io
import re
import sqlite3
import tarfile
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import quote, urlsplit

from catalog import ROOT, regions

DATABASE_SHA = "19e5ff513ee0b8946e89c4cb3b22c0c1029c9b9e0f3f20109715da6c85c60ad6"
ARCHIVE_SHA = "83cb3618f2f2cce15db52ebfccc457ccb19965506be552c08e12ffefce573c98"
COMMIT = '9c2db640d5c38228da8cd8c4220086546dff7d59'
ALT = 'https://github.com/laubeing-droid/legal-cn-core-codices/blob/' + COMMIT + '/'
OUTPUT = ROOT/'data/规章清单'
COLUMNS = '编号 地区代码 地区 题名 来源类别 来源状态 上游日期 上游施行日期 上游令号 官方来源 补充底本 条文记录数 复核提示 正文SHA256'.split()
STATUS = {'effective': '上游标为有效', 'superseded': '历史版本', 'pending': '上游标为待施行'}
ADDITIONAL = '补充镜像'
MAIN = '规章库条文快照'
HOLD = {
    27001:(27000,'同题名正文完全一致，保留上游标为有效的文本'),
    27494:(27508,'同一公布令和正文，题名少一市字'),
    27676:(27673,'正文为山东省医疗保障基金监督管理办法'),
    28328:(28496,'正文为北京市体育运动项目经营单位安全生产规定'),
    29681:(29680,'正文为马鞍山市二次供水管理办法'),
    33614:(33616,'正文为忻州市住宅物业消防安全管理规定'),
}


def check_digest(path, expected):
    digest = hashlib.sha256()
    with path.open('rb') as f:
        for part in iter(lambda:f.read(2**22), b''):
            digest.update(part)
    if digest.hexdigest() != expected:
        raise ValueError(f"来源版本不匹配 {path}")


def identity(value):
    return re.sub(r'[\s\u200b\u3000“”"（）()《》·、，：]', '', unicodedata.normalize("NFKC",value))


def link_key(url):
    u = urlsplit(url)
    return (u.netloc.removeprefix('www.').lower(), u.path.rstrip('/'), u.query) if u.netloc else None


def classify(row, nodes, children, by_name):
    province = by_name[(row["law_province"],)]
    city = row['law_city']
    if not city:
        if row['law_level'] != 'province':
            raise ValueError(row)
        return province
    candidates = []
    for key in children[province]:
        city_node = nodes[key]
        fullname = city_node['name']
        if city_node['level'] != 2:
            continue
        if (city in (fullname,fullname.removesuffix('市')) or
            (city_node['kind']=='自治州' and city.removesuffix('州') and
             fullname.startswith(city.removesuffix('州')))):
            candidates.append(key)
    if len(candidates) != 1:
        raise ValueError((row['law_name'],city,candidates))
    return candidates[0]


def alt_records(archive):
    with tarfile.open(archive,mode='r|gz') as tar:
        for entry in tar:
            if not (entry.isfile() and entry.name.endswith('.md') and
                    '/06_规章/02_地方政府规章/' in entry.name):
                continue
            raw = tar.extractfile(entry).read().decode('utf-8-sig')
            yield parse_alt(entry.name,raw)


def parse_alt(name,raw):
    title,day,state,uid = Path(name).stem.rsplit('_',3)
    full = re.search(r'^title: "(.*)"$',raw,re.M)
    if full: title=full[1].strip()
    code = uid.split('-')[-1][4:8]+'00'
    url = next(iter(re.findall(r'原文链接[:：].{0,21}?\((https?://[^\n ]+)\)',raw)),'')
    text = raw.split('---\n',2)[2].split('\n---\n')[0].strip()
    text = re.sub(r'^# [^\n]+\n+', '', text, count=1)
    text = re.sub(r'^#{2,6}\s+', '', text, flags=re.M).replace('**','')
    text = re.sub(r'^> ?', '', text, flags=re.M).strip()
    text = re.sub(r'(。)政策解读：https?://[^\n]+$' ,r'\1',text)
    evidence = ALT + quote(name.split('/',1)[1], safe='/')
    ident = 'a'+hashlib.sha256(uid.encode()).hexdigest()[:15]
    return dict(id=ident,code=code,title=title,day=day if day!='1970-01-01' else '',
                state=state,verified='OFFICIAL_INDEX_METADATA_VERIFIED' in raw[:750],
                url=url,link=evidence,body=text)


def collect(db, archive, old, save):
    nodes, by_name, children = regions()
    conn = sqlite3.connect(db.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA trusted_schema=OFF')
    rows = {v['id']:dict(v) for v in conn.execute(
        "SELECT * FROM law_versions WHERE law_type='local_government_rule' ORDER BY id")}
    if len(rows)!=7636:
        raise ValueError("规章版本数量异常")
    keys, urls, alternatives = defaultdict(list), {}, defaultdict(list)
    for i,v in rows.items():
        v['code'] = classify(v,nodes,children,by_name)
        v['title'] = v['law_name'].replace('\u200b','').strip()
        keys[v['code'],identity(v['title'])].append(i)
        if v['source_url']:
            urls[link_key(v['source_url'])] = i
    additions, counts = [], Counter()
    for a in alt_records(archive):
        match = keys.get((a['code'],identity(a['title'])),[])
        by_url = urls.get(link_key(a['url']))
        if by_url is not None and rows[by_url]['code'] == a['code']:
            alternatives[by_url].append(a)
            counts['matched_link']+=1
        elif match:
            if len(match)==1:
                alternatives[match[0]].append(a)
            else:
                for i in match:
                    if a['day'] and a['day']==rows[i]['publish_date']:
                        alternatives[i].append(a)
            counts['matched_name']+=1
        else:
            additions.append(a)
    if sum(counts.values())+len(additions)!=6194:
        raise ValueError('补充来源文件数量异常')
    articles = defaultdict(list)
    for art in conn.execute("SELECT version_id,article_number,article_number_num,content FROM law_articles "
                            "WHERE law_type='local_government_rule' ORDER BY id"):
        articles[art[0]].append(tuple(art[1:]))
    conn.close()
    seen, unique, body_hash, all_rows = set(),set(),{},defaultdict(list)
    pending_writes=[]
    def add(key,code,title,kind,state,start,eff,number,official,extra,n,notes,body):
        if not body.strip():
            raise ValueError(('无正文',title))
        if identity(title) in old or key in seen:
            raise ValueError(('与原库同名或编号重复',title,key))
        if state!='历史版本':
            namekey=code,identity(title), start if kind==ADDITIONAL else ''
            if namekey in unique: raise ValueError(('重复题名',namekey))
            unique.add(namekey)
        seen.add(key)
        if not official:
            notes.append('缺独立官网链接')
        elif not (urlsplit(official).hostname or '').endswith('.gov.cn'):
            notes.append('原址为数字地址')
        if '|' in title or '\n' in title or not re.fullmatch('[a-z0-9A-Z-]+',key):
            raise ValueError((title,key))
        if '\ufffd' in body:
            notes.append('原文转码异常')
        if key in ('g31347','g31359'):
            body=body.rstrip().removesuffix('【关闭窗口】')
        if key=='g32903':
            body=body.split('《哈密市暴雨灾害防御办法》政策解读（图文版）:http://')[0]
        data=(body.strip()+'\n').encode()
        digest=hashlib.sha256(data).hexdigest()
        if digest in body_hash:
            raise ValueError(('重复正文',key,body_hash[digest],title))
        body_hash[digest]=key
        path=ROOT.joinpath('地区',*nodes[code]['path'],'本级','规章原文',key+'.txt')
        pending_writes.append((path,data))
        all_rows[code[:2]].append([key,code,nodes[code]['name'],title,kind,state,start,eff,
                                   number,official,extra,n,'、'.join(notes),digest])
    held=io.StringIO()
    issues_table=csv.writer(held,lineterminator='\n')
    issues_table.writerow(['来源编号','题名','处理原因','正文实际对应记录','来源地址'])
    for i,v in rows.items():
        key='g'+str(i)
        arr=articles.get(i,[])
        if len(arr)!=v['article_count']: raise ValueError((i,len(arr)))
        if i in HOLD:
            keep,reason = HOLD[i]
            if arr != articles[keep]: raise ValueError(('版本比对已改变',i))
            issues_table.writerow([key,v['title'],reason,'g'+str(keep),v['source_url']])
            continue
        body='\n\n'.join((label+'　' if label!='全文' else '')+content for label,num,content in arr)
        issues=[]; extra=''
        if not arr:
            choice=[a for a in alternatives[i] if a['url'] and link_key(a['url'])==link_key(v['source_url'])]
            if not choice:
                choice=[a for a in alternatives[i] if a['day'] and a['day']==v['publish_date']]
            if not choice and len(alternatives[i])==1: choice=alternatives[i]
            if len(choice)!=1: raise ValueError((i, v['title'],len(choice)))
            body=choice[0]['body']; extra=choice[0]['link']
            issues.append('以同版补充底本补文')
            if not choice[0]['verified']: issues.append('补文待逐字复核')
            if choice[0]['day'] and v['publish_date'] and choice[0]['day']!=v['publish_date']:
                issues.append('来源间日期有差异')
            counts['restored']+=1
        elif [n for _,n,_ in arr] != list(range(1,len(arr)+1)) and arr[0][0]!='全文':
            issues.append('条号待复核')
        if v['source_gap'] and '条号待复核' not in issues: issues.append('条号待复核')
        if i==28156: issues.append('2003年为旧版日期，参见2023年公布文本')
        if not v['source_url'] and len(alternatives[i])==1:
            extra=alternatives[i][0]['link']
        add(key,v['code'],v['title'],MAIN,STATUS[v['status']],v['publish_date'],
            v['effective_date'],v['order_no'],v['source_url'],extra,len(arr) or '',issues,body)
    pending_writes.append((ROOT/'data/规章排重与错配.csv',held.getvalue().encode()))
    for a in additions:
        issues=['补充来源待复核']
        if not a['verified']: issues.append('上游标为候选')
        add(a['id'],a['code'],a['title'],ADDITIONAL,'待复核',a['day'],'','',a['url'],a['link'],'',issues,a['body'])
    for prefix,records in sorted(all_rows.items()):
        out=io.StringIO()
        writer=csv.writer(out,lineterminator='\n')
        writer.writerow(COLUMNS)
        writer.writerows(sorted(records,key=lambda x:(x[1],x[3],x[0])))
        pending_writes.append((OUTPUT/(prefix+'.csv'),out.getvalue().encode()))
    if save:
        for path,data in pending_writes:
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists() or path.read_bytes()!=data:
                path.write_bytes(data)
    else:
        for path,data in pending_writes:
            if not path.is_file() or path.read_bytes()!=data:
                raise ValueError(f"快照差异 {path}")
    print("主来源版本",len(rows),"补充候选",len(additions),"条文记录",sum(len(v) for v in articles.values()))
    print("按原网址匹配",counts['matched_link'],"按地区题名匹配",counts['matched_name'],"补文",counts['restored'])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('database','supplement','against'):
        p.add_argument('--'+name,required=True,type=Path)
    p.add_argument('--write',action='store_true',help='写入正文与清单。省略时逐字节复验')
    args=p.parse_args()
    check_digest(args.database,DATABASE_SHA)
    check_digest(args.supplement,ARCHIVE_SHA)
    with args.against.open(encoding="utf-8-sig") as f:
        old={identity(r['法规']) for r in csv.DictReader(f)}
    if not old: raise ValueError("地方性法规比对清单为空")
    collect(args.database,args.supplement,old,args.write)


if __name__=='__main__': main()
