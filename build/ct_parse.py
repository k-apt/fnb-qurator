"""캐치테이블 원본 HTML에서 대표 메뉴(이름+가격)와 og:image 를 뽑는다."""
import gzip, re, os, json, sys

SRC = '/workspace/catchtable_db/raw/html'
OUT = '/workspace/fnb-curator/work/ct_menu.jsonl'

NAME = re.compile(r'<span class="[^"]*pu4po35[^"]*"[^>]*><span class="[^"]*wtjf906"[^>]*>([^<]{1,60})</span>')
PRICE = re.compile(r'<span class="[^"]*_1d7tebg2[^"]*"[^>]*><span class="[^"]*wtjf906"[^>]*>([^<]{1,20})</span>')
OG = re.compile(r'<meta property="og:image" content="([^"]+)"')
SECT = re.compile(r'data-testid="shop-menu"(.*?)(data-shop-display-section=|$)', re.S)
PR = re.compile(r'^\s*(\d{1,3}(?:,\d{3})*)\s*원\s*$')


def parse(html):
    items = []
    m = SECT.search(html)
    if m:
        seg = m.group(1)
        toks = []
        for mm in re.finditer(
                r'<span class="[^"]*(pu4po35|_1d7tebg2)[^"]*"[^>]*><span class="[^"]*wtjf906"[^>]*>([^<]{1,60})</span>', seg):
            toks.append((mm.group(1), mm.group(2).strip()))
        cur = None
        for kind, txt in toks:
            if kind == 'pu4po35':
                cur = txt
            else:
                if cur and PR.match(txt):
                    items.append((cur, int(PR.match(txt).group(1).replace(',', ''))))
                cur = None
    og = OG.search(html)
    return items, (og.group(1) if og else '')


def main():
    files = sorted(os.listdir(SRC))
    out = open(OUT, 'w', encoding='utf-8')
    n = 0
    for fn in files:
        alias = fn[:-8].strip()
        try:
            html = gzip.open(os.path.join(SRC, fn), 'rb').read().decode('utf-8', 'ignore')
        except Exception as e:
            continue
        items, og = parse(html)
        # 중복 메뉴명 제거, 가격 0원 제외
        seen, cl = set(), []
        for nm, p in items:
            k = nm.replace(' ', '').lower()
            if k in seen or p <= 0:
                continue
            seen.add(k)
            cl.append([nm, p])
            if len(cl) >= 8:
                break
        out.write(json.dumps({'alias': alias, 'og': og, 'items': cl}, ensure_ascii=False) + '\n')
        n += 1
        if n % 2000 == 0:
            print(n, flush=True)
    out.close()
    print('done', n)


if __name__ == '__main__':
    main()
