"""Japanese address normalisation: pref / ward(city-ward) / town."""
import re

PREF_JA = ['北海道','青森県','岩手県','宮城県','秋田県','山形県','福島県','茨城県','栃木県','群馬県',
 '埼玉県','千葉県','東京都','神奈川県','新潟県','富山県','石川県','福井県','山梨県','長野県',
 '岐阜県','静岡県','愛知県','三重県','滋賀県','京都府','大阪府','兵庫県','奈良県','和歌山県',
 '鳥取県','島根県','岡山県','広島県','山口県','徳島県','香川県','愛媛県','高知県','福岡県',
 '佐賀県','長崎県','熊本県','大分県','宮崎県','鹿児島県','沖縄県']
SHORT = {'東京':'東京都','大阪':'大阪府','京都':'京都府','北海道':'北海道'}
CITIES = ['札幌市','仙台市','さいたま市','千葉市','横浜市','川崎市','相模原市','新潟市','静岡市','浜松市',
 '名古屋市','京都市','大阪市','堺市','神戸市','岡山市','広島市','北九州市','福岡市','熊本市']
CITY_PREF = {'札幌市':'北海道','仙台市':'宮城県','さいたま市':'埼玉県','千葉市':'千葉県','横浜市':'神奈川県',
 '川崎市':'神奈川県','相模原市':'神奈川県','新潟市':'新潟県','静岡市':'静岡県','浜松市':'静岡県',
 '名古屋市':'愛知県','京都市':'京都府','大阪市':'大阪府','堺市':'大阪府','神戸市':'兵庫県',
 '岡山市':'岡山県','広島市':'広島県','北九州市':'福岡県','福岡市':'福岡県','熊本市':'熊本県'}

FW = str.maketrans('０１２３４５６７８９', '0123456789')
RUN = re.compile(r'\d+')
MAYBE_NUM_TOKENS = ('丁目', '番地', '番', '号', '-', '−', 'ー', '―', '－', '‐', '‑', '–', '—', 'ｰ', ' ') 
KANJI_NUM = re.compile(r'[一二三四五六七八九十]+(?=丁目)')


def norm(s):
    s = str(s).translate(FW)
    s = s.replace('\u3000', ' ')
    s = re.sub(r'〒\s*\d{3}[-−]?\d{4}', ' ', s)
    s = re.sub(r'^(日本|일본)[、,\s]*', '', s.strip())
    return re.sub(r'\s+', ' ', s).strip()


def find_pref(s):
    best = None
    for p in PREF_JA:
        i = s.find(p)
        if i >= 0 and (best is None or i < best[1]):
            best = (p, i, len(p))
    if best:
        return best
    for k, v in SHORT.items():
        for m in re.finditer(k, s):
            i = m.start()
            nxt = s[i + len(k):i + len(k) + 1]
            if nxt in ('市', '府', '都', '県'):
                continue
            if i > 0 and s[i - 1] not in ' 　,、':
                continue
            return (v, i, len(k))
    return None


def cut_town(s):
    """Cut the trailing address-number block off a town string."""
    cands = []
    for m in RUN.finditer(s):
        after = s[m.end():m.end() + 2]
        if any(after.startswith(t) for t in MAYBE_NUM_TOKENS) or after == '':
            cands.append(m.start())
            break
    for m in KANJI_NUM.finditer(s):
        cands.append(m.start())
        break
    if cands:
        return s[:min(cands)]
    # a number run that is not followed by an address marker belongs to the name
    return s


def split_addr(a):
    if not isinstance(a, str):
        return '', '', '', ''
    s = norm(a)
    got = find_pref(s)
    pref = ''
    if got:
        pref, i, ln = got
        s = s[i + ln:].strip(' 　,、')
        got2 = find_pref(s)
        if got2 and got2[1] <= 24 and s[got2[1]:got2[1] + len(got2[0])] in PREF_JA:
            s = s[got2[1] + got2[2]:].strip(' 　,、')
    ward = town = ''
    for c in CITIES:
        if s.startswith(c):
            s = s[len(c):]
            m = re.match(r'^(.{1,4}?区)', s)
            if m:
                ward = c + m.group(1)
                s = s[m.end():]
            else:
                ward = c
            if not pref:
                pref = CITY_PREF.get(c, '')
            break
    if not ward:
        m = re.match(r'^(.{1,6}?区)', s)
        if m:
            ward = m.group(1)
            s = s[m.end():]
        else:
            m = re.match(r'^(.{1,10}?(?:市|郡.{1,8}?(?:町|村)|町|村))', s)
            if m:
                ward = m.group(1)
                s = s[m.end():]
    s = s.strip(' 　,、')
    t = cut_town(s).strip(' 　,、-—−')
    if '入ル' in t:
        t = t.split('入ル')[-1]
    if len(t) > 12:
        t = t[:12]
    return pref, ward, t, s
