"""Build the Japan web dataset for the F&B curation site.

Inputs
  data/japan_fnb_master.parquet  (59,178 x 53 integrated DB)
  raw/*.jsonl                    (source records, for photos / addresses / links)
Outputs
  /workspace/fnb-curator/data/jp/index.json
  /workspace/fnb-curator/data/jp/{pref}[_k].json
  /workspace/fnb-curator/data/jp/featured.json
"""
import os, sys, re, json, math
import collections
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from addr import split_addr, PREF_JA, norm as addr_norm

BASE = '/workspace/japan_fnb_db'
OUT = '/workspace/fnb-curator/data/jp'
os.makedirs(OUT, exist_ok=True)

PREF_KO = {
 'hokkaido':('北海道','홋카이도'),'aomori':('青森県','아오모리'),'iwate':('岩手県','이와테'),
 'miyagi':('宮城県','미야기'),'akita':('秋田県','아키타'),'yamagata':('山形県','야마가타'),
 'fukushima':('福島県','후쿠시마'),'ibaraki':('茨城県','이바라키'),'tochigi':('栃木県','도치기'),
 'gunma':('群馬県','군마'),'saitama':('埼玉県','사이타마'),'chiba':('千葉県','지바'),
 'tokyo':('東京都','도쿄'),'kanagawa':('神奈川県','가나가와'),'niigata':('新潟県','니가타'),
 'toyama':('富山県','도야마'),'ishikawa':('石川県','이시카와'),'fukui':('福井県','후쿠이'),
 'yamanashi':('山梨県','야마나시'),'nagano':('長野県','나가노'),'gifu':('岐阜県','기후'),
 'shizuoka':('静岡県','시즈오카'),'aichi':('愛知県','아이치'),'mie':('三重県','미에'),
 'shiga':('滋賀県','시가'),'kyoto':('京都府','교토'),'osaka':('大阪府','오사카'),
 'hyogo':('兵庫県','효고'),'nara':('奈良県','나라'),'wakayama':('和歌山県','와카야마'),
 'tottori':('鳥取県','돗토리'),'shimane':('島根県','시마네'),'okayama':('岡山県','오카야마'),
 'hiroshima':('広島県','히로시마'),'yamaguchi':('山口県','야마구치'),'tokushima':('徳島県','도쿠시마'),
 'kagawa':('香川県','가가와'),'ehime':('愛媛県','에히메'),'kochi':('高知県','고치'),
 'fukuoka':('福岡県','후쿠오카'),'saga':('佐賀県','사가'),'nagasaki':('長崎県','나가사키'),
 'kumamoto':('熊本県','구마모토'),'oita':('大分県','오이타'),'miyazaki':('宮崎県','미야자키'),
 'kagoshima':('鹿児島県','가고시마'),'okinawa':('沖縄県','오키나와'),
}
JA2KEY = {v[0]: k for k, v in PREF_KO.items()}
JA2KO = {v[0]: v[1] for k, v in PREF_KO.items()}

# ---------------------------------------------------------------- genres
GENRES_KO = ['스시·회', '일본 요리·가이세키', '야키니쿠·고기', '이자카야·술집', '라멘·면',
             '덴푸라·튀김·돈카츠', '프렌치·이탈리안', '중식', '아시안·에스닉',
             '철판·꼬치·야키토리', '카페·디저트', '바·와인', '양식·카레·스테이크', '기타']
GENRES_JA = ['寿司・鮨', '和食・日本料理', '焼肉・肉', '居酒屋', 'ラーメン・麺',
             '天ぷら・揚げ物', 'フレンチ・イタリアン', '中華', 'アジア・エスニック',
             '鉄板・串焼き', 'カフェ・スイーツ', 'バー・ワイン', '洋食・カレー', 'その他']

G_RULES = [
 (0, ['寿司', '鮨', 'スシ', '스시', '초밥', 'sushi']),
 (5, ['天ぷら', '天婦羅', '덴푸라', 'とんかつ', 'トンカツ', '돈카츠', '돈까스', '揚げ物', 'フライ', '串カツ', '唐揚', 'うなぎ', '장어', '鰻']),
 (4, ['ラーメン', '라멘', 'つけ麺', '쓰케멘', '蕎麦', 'そば', '소바', 'うどん', '우동', 'まぜそば', '아부라소바', '麺', 'ラ-メン']),
 (2, ['焼肉', '야키니쿠', 'ホルモン', '호르몬', 'ステーキ', '스테이크', 'しゃぶしゃぶ', '샤브샤브', 'すき焼き', '스키야키', '肉料理']),
 (9, ['焼鳥', '焼き鳥', '야키토리', 'お好み焼き', '오코노미야키', 'もんじゃ', 'たこ焼き', '鉄板', '串焼', '串揚']),
 (3, ['居酒屋', '이자카야', 'ダイニングバー', '다이닝바', 'バル', '酒場', '炉端', '海鮮居酒屋']),
 (11, ['バー', '바', 'カクテル', '칵테일', 'ワイン', '와인', 'ビアガーデン', 'クラフトビール', '立ち飲み']),
 (6, ['フレンチ', '프렌치', 'フランス', 'イタリアン', '이탈리안', 'パスタ', '파스타', 'ピザ', '피자', 'ビストロ', 'スペイン', '스페인', 'イノベーティブ', '이노베디부', '現代風', '創作料理']),
 (7, ['中華', '중식', '中国料理', '点心', '딤섬', '飲茶', '餃子', '교자', '台湾']),
 (8, ['アジア', '아시안', 'エスニック', '에스닉', '韓国', '한국', 'タイ', '태국', 'ベトナム', '베트남', 'インド', '인도', 'ネパール', '스리랑카', 'マレーシア']),
 (10, ['カフェ', '카페', 'スイーツ', '디저트', 'ケーキ', '케이크', 'パン', '빵', 'ベーカリー', '和菓子', '화과자', '甘味', '喫茶', 'コーヒー', '커피', 'アイス', 'ジェラート']),
 (12, ['洋食', '양식', 'カレー', '카레', 'ハンバーグ', '함박', 'コロッケ', 'オムライス', 'オム', 'グラタン', 'サンドイッチ', '샌드위치', 'ビュッフェ', '뷔페', 'バイキング']),
 (1, ['和食', '日本料理', '일본 요리', '일식', '割烹', '懐石', '가이세키', '会席', '料亭', '郷土', '향토', '精進', '京料理', 'japanese', '懐石料理', '旅館', '료칸']),
]
BAD_GENRE = set(['東京', '大阪', '京都', '港区', '名古屋', '福岡', 'その他グルメ', 'カラオケ・パーティ', '各国料理'])


def genre_idx(g):
    if not isinstance(g, str):
        return 13
    s = g.strip()
    if not s or s in BAD_GENRE:
        return 13
    # an address leaked into the genre column
    if s in JA2KEY or s in PREF_KO.values() or re.fullmatch(r'.{1,4}[区市町村]', s):
        return 13
    for idx, kws in G_RULES:
        for k in kws:
            if k in s:
                return idx
    return 13


# ---------------------------------------------------------------- korean names for places
WARD_KO = {
 '大阪市北区':'오사카 기타구','渋谷区':'시부야구','港区':'미나토구','大阪市中央区':'오사카 주오구',
 '新宿区':'신주쿠구','札幌市中央区':'삿포로 주오구','中央区':'주오구','福岡市中央区':'후쿠오카 주오구',
 '千代田区':'지요다구','京都市中京区':'교토 나카교구','名古屋市中区':'나고야 나카구',
 '福岡市博多区':'후쿠오카 하카타구','仙台市青葉区':'센다이 아오바구','台東区':'다이토구',
 '新潟市中央区':'니가타 주오구','鹿児島市':'가고시마시','豊島区':'도시마구','京都市下京区':'교토 시모교구',
 '岐阜市':'기후시','世田谷区':'세타가야구','目黒区':'메구로구','名古屋市中村区':'나고야 나카무라구',
 '函館市':'하코다테시','那覇市':'나하시','京都市東山区':'교토 히가시야마구','静岡市葵区':'시즈오카 아오이구',
 '神戸市中央区':'고베 주오구','大阪市西区':'오사카 니시구','品川区':'시나가와구','大阪市浪速区':'오사카 나니와구',
 '高松市':'다카마쓰시','杉並区':'스기나미구','大阪市福島区':'오사카 후쿠시마구',
 '北九州市小倉北区':'기타큐슈 고쿠라기타구','江東区':'고토구','さいたま市大宮区':'사이타마 오미야구',
 '西宮市':'니시노미야시','横浜市中区':'요코하마 나카구','岡山市北区':'오카야마 기타구','宇都宮市':'우쓰노미야시',
 '船橋市':'후나바시시','千葉市中央区':'지바 주오구','大田区':'오타구','金沢市':'가나자와시','墨田区':'스미다구',
 '京都市左京区':'교토 사쿄구','奈良市':'나라시','大分市':'오이타시','大阪市天王寺区':'오사카 덴노지구',
 '大阪市淀川区':'오사카 요도가와구','水戸市':'미토시','川越市':'가와고에시','大阪市都島区':'오사카 미야코지마구',
 '中野区':'나카노구','旭川市':'아사히카와시','長岡市':'나가오카시','京都市伏見区':'교토 후시미구',
 '高槻市':'다카쓰키시','富山市':'도야마시','京都市右京区':'교토 우쿄구','東大阪市':'히가시오사카시',
 '横浜市西区':'요코하마 니시구','足立区':'아다치구','福岡市東区':'후쿠오카 히가시구','武蔵野市':'무사시노시',
 '大阪市阿倍野区':'오사카 아베노구','福岡市早良区':'후쿠오카 사와라구','柏市':'가시와시',
 '静岡市清水区':'시즈오카 시미즈구','沖縄市':'오키나와시','文京区':'분쿄구','佐賀市':'사가시',
 '札幌市北区':'삿포로 기타구','静岡市駿河区':'시즈오카 스루가구','仙台市宮城野区':'센다이 미야기노구',
 '名古屋市千種区':'나고야 지쿠사구','久留米市':'구루메시','高知市':'고치시','堺市堺区':'사카이 사카이구',
 '板橋区':'이타바시구','和歌山市':'와카야마시','長野市':'나가노시','江戸川区':'에도가와구','沼津市':'누마즈시',
 '京都市上京区':'교토 가미교구','松山市':'마쓰야마시','さいたま市浦和区':'사이타마 우라와구',
 '川口市':'가와구치시','北区':'기타구','京都市北区':'교토 기타구','葛飾区':'가쓰시카구',
 '名古屋市西区':'나고야 니시구','福岡市南区':'후쿠오카 미나미구','立川市':'다치카와시','豊中市':'도요나카시',
 '名古屋市東区':'나고야 히가시구','秋田市':'아키타시','大阪市生野区':'오사카 이쿠노구',
 '大阪市西成区':'오사카 니시나리구','浦添市':'우라소에시','町田市':'마치다시','京都市南区':'교토 미나미구',
 '鎌倉市':'가마쿠라시','所沢市':'도코로자와시','大垣市':'오가키시','つくば市':'쓰쿠바시','福岡市西区':'후쿠오카 니시구',
 '盛岡市':'모리오카시','帯広市':'오비히로시','広島市中区':'히로시마 나카구','北九州市八幡西区':'기타큐슈 야하타니시구',
 '仙台市若林区':'센다이 와카바야시구','仙台市太白区':'센다이 다이하쿠구','市川市':'이치카와시','三島市':'미시마시',
 '各務原市':'가카미가하라시','熊本市中央区':'구마모토 주오구','大阪市東成区':'오사카 히가시나리구',
 '高崎市':'다카사키시','練馬区':'네리마구','横浜市神奈川区':'요코하마 가나가와구','青森市':'아오모리시',
 '札幌市白石区':'삿포로 시로이시구','吹田市':'스이타시','札幌市西区':'삿포로 니시구','宜野湾市':'기노완시',
 '小樽市':'오타루시','高山市':'다카야마시','松本市':'마쓰모토시','枚方市':'히라카타시',
 '札幌市豊平区':'삿포로 도요히라구','札幌市厚別区':'삿포로 아쓰베쓰구','札幌市東区':'삿포로 히가시구',
 '福岡市博多区':'후쿠오카 하카타구','横浜市鶴見区':'요코하마 쓰루미구','横浜市港北区':'요코하마 고호쿠구',
 '川崎市川崎区':'가와사키 가와사키구','名古屋市中川区':'나고야 나카가와구','名古屋市昭和区':'나고야 쇼와구',
 '名古屋市名東区':'나고야 메이토구','名古屋市瑞穂区':'나고야 미즈호구','名古屋市熱田区':'나고야 아쓰타구',
 '京都市山科区':'교토 야마시나구','大阪市住吉区':'오사카 스미요시구','大阪市東淀川区':'오사카 히가시요도가와구',
 '大阪市平野区':'오사카 히라노구','大阪市旭区':'오사카 아사히구','大阪市港区':'오사카 미나토구',
 '大阪市大正区':'오사카 다이쇼구','大阪市此花区':'오사카 고노하나구','大阪市東住吉区':'오사카 히가시스미요시구',
 '神戸市北区':'고베 기타구','神戸市東灘区':'고베 히가시나다구','神戸市灘区':'고베 나다구','神戸市兵庫区':'고베 효고구',
 '神戸市長田区':'고베 나가타구','神戸市須磨区':'고베 스마구','神戸市垂水区':'고베 다루미구','神戸市西区':'고베 니시구',
 '広島市西区':'히로시마 니시구','広島市南区':'히로시마 미나미구','広島市東区':'히로시마 히가시구',
 '北九州市小倉南区':'기타큐슈 고쿠라미나미구','北九州市門司区':'기타큐슈 모지구','北九州市八幡東区':'기타큐슈 야하타히가시구',
 '熊本市東区':'구마모토 히가시구','熊本市西区':'구마모토 니시구','熊本市南区':'구마모토 미나미구','熊本市北区':'구마모토 기타구',
 '岡山市中区':'오카야마 나카구','岡山市南区':'오카야마 미나미구','岡山市東区':'오카야마 히가시구',
 'さいたま市北区':'사이타마 기타구','さいたま市見沼区':'사이타마 미누마구','さいたま市中央区':'사이타마 주오구',
 'さいたま市桜区':'사이타마 사쿠라구','さいたま市南区':'사이타마 미나미구','さいたま市緑区':'사이타마 미도리구',
 '千葉市花見川区':'지바 하나미가와구','千葉市稲毛区':'지바 이나게구','千葉市若葉区':'지바 와카바구',
 '千葉市美浜区':'지바 미하마구','千葉市緑区':'지바 미도리구','新潟市東区':'니가타 히가시구','新潟市西区':'니가타 니시구',
 '新潟市江南区':'니가타 고난구','新潟市秋葉区':'니가타 아키하구','新潟市南区':'니가타 미나미구','新潟市北区':'니가타 기타구',
 '静岡市葵区':'시즈오카 아오이구','浜松市中区':'하마마쓰 나카구','浜松市東区':'하마마쓰 히가시구',
 '堺市北区':'사카이 기타구','堺市西区':'사카이 니시구','堺市東区':'사카이 히가시구','堺市南区':'사카이 미나미구',
 '堺市中区':'사카이 나카구','相模原市中央区':'사가미하라 주오구','相模原市緑区':'사가미하라 미도리구',
}

TOWN_KO = {
 '本町':'혼마치','銀座':'긴자','中央':'주오','栄':'사카에','新宿':'신주쿠','梅田':'우메다','赤坂':'아카사카',
 '名駅':'메이에키','西新宿':'니시신주쿠','神宮前':'진구마에','道玄坂':'도겐자카','新橋':'신바시',
 '歌舞伎町':'가부키초','丸の内':'마루노우치','福島':'후쿠시마','天神橋':'덴진바시','一番町':'이치반초',
 '曽根崎新地':'소네자키신치','上野':'우에노','六本木':'롯폰기','大名':'다이묘','錦':'니시키',
 '南5条西':'미나미5조니시','浅草':'아사쿠사','南3条西':'미나미3조니시','東心斎橋':'히가시신사이바시',
 '渋谷':'시부야','宇田川町':'우다가와초','難波':'난바','堂山町':'도야마초','南4条西':'미나미4조니시',
 '南青山':'미나미아오야마','天神':'텐진','西麻布':'니시아자부','西池袋':'니시이케부쿠로','中央町':'주오초',
 '恵比寿西':'에비스니시','百人町':'햐쿠닌초','栄町':'사카에마치','恵比寿':'에비스','日本橋':'니혼바시',
 '上目黒':'가미메구로','大久保':'오쿠보','大手町':'오테마치','心斎橋筋':'신사이바시스지','仲町':'나카초',
 '芝田':'시바타','曽根崎':'소네자키','西天満':'니시텐마','難波中':'난바나카','南6条西':'미나미6조니시',
 '東池袋':'히가시이케부쿠로','西心斎橋':'니시신사이바시','麻布十番':'아자부주반','東大通':'히가시오도리',
 '博多駅中央街':'하카타역주오가이','弁天':'벤텐','国分町':'고쿠분초','東野田町':'히가시노다마치',
 '恵比寿南':'에비스미나미','元町':'모토마치','新町':'신마치','中野':'나카노','堂島':'도지마','虎ノ門':'도라노몬',
 '大深町':'오후카초','千日前':'센니치마에','東町':'히가시마치','難波千日前':'난바센니치마에','南町':'미나미마치',
 '築地':'쓰키지','阿倍野筋':'아베노스지','春吉':'하루요시','博多駅前':'하카타역앞','今泉':'이마이즈미',
 '紺屋町':'곤야초','道頓堀':'도톤보리','吉祥寺本町':'기치조지혼초','有楽町':'유라쿠초','神楽坂':'가구라자카',
 '北沢':'기타자와','桜木町':'사쿠라기초','高田馬場':'다카다노바바','富士見':'후지미','南池袋':'미나미이케부쿠로',
 '博多駅東':'하카타역히가시','西五反田':'니시고탄다','北長狭通':'기타나가사도리','魚町':'우오마치',
 '幸町':'사이와이초','北青山':'기타아오야마','宮町':'미야마치','日本橋人形町':'니혼바시닌교초',
 '南2条西':'미나미2조니시','中洲':'나카스','鍛冶町':'가지초','大須':'오스','高砂':'다카사고','末広町':'스에히로초',
 '西中洲':'니시나카스','西中島':'니시나카지마','南1条西':'미나미1조니시','神田神保町':'간다진보초',
 '南船場':'미나미센바','南幸':'미나미사이와이','東千石町':'히가시센고쿠초','千駄ヶ谷':'센다가야','片町':'가타마치',
 '薬院':'야쿠인','白金':'시로카네','代々木':'요요기','住吉':'스미요시','緑町':'미도리초','角田町':'가쿠다초',
 '中町':'나카초','自由が丘':'지유가오카','日本橋室町':'니혼바시무로마치','大町':'오마치','西蒲田':'니시카마타',
 '渡辺通':'와타나베도리','西新':'니시진','花園':'하나조노','広尾':'히로오','外神田':'소토칸다','北堀江':'기타호리에',
 '池袋':'이케부쿠로','芝':'시바','円山町':'마루야마초','港南':'고난','恵美須東':'에비스히가시',
 '小松原町':'고마쓰바라초','都町':'미야코초','亀戸':'가메이도','宗右衛門町':'소에몬초','錦町':'니시키초',
 '祇園町南側':'기온','千住':'센주','旭町':'아사히초','柏':'가시와','谷町':'다니마치','牧志':'마키시',
 '両替町':'료가에초','昭和町':'쇼와초','相生町':'아이오이초','東山':'히가시야마','高円寺北':'고엔지기타',
 '池田町':'이케다초','瓦町':'가와라마치','茶屋町':'차야마치','中山手通':'나카야마테도리','蒲田':'가마타',
 '十三本町':'주소혼마치','金山':'가나야마','太子堂':'다이시도','新富町':'신토미초','中崎西':'나카자키니시',
 '榴岡':'루쓰가오카','久茂地':'구모지','青葉台':'아오바다이','湯島':'유시마','大門町':'다이몬초',
 '三軒茶屋':'산겐자야','若松町':'와카마쓰초','内神田':'우치칸다','椿町':'쓰바키초','江戸堀':'에도보리',
 '北浜':'기타하마','曙町':'아케보노초','原町田':'하라마치다','神田町':'간다초','3条通':'3조도리',
 '三宮町':'산노미야초','南堀江':'미나미호리에','長住町':'나가스미초','鶴屋町':'쓰루야초','桜町':'사쿠라초',
 '西原':'니시하라','神田三崎町':'간다미사키초','江東橋':'고토부시','祇園町北側':'기온','城北町':'조호쿠초',
 '東桜':'히가시사쿠라','小町':'고마치','富岡':'도미오카','住吉町':'스미요시초','南7条西':'미나미7조니시',
 '平野町':'히라노초','高円寺南':'고엔지미나미','山之口町':'야마노구치초','表町':'오모테마치','八幡':'야하타',
 '桜丘町':'사쿠라가오카초','京町':'교마치','泉':'이즈미','北1条西':'기타1조니시','鷹番':'다카반',
 '上本町':'우에혼마치','西新橋':'니시신바시','駅前':'역앞','京町堀':'교마치보리','吉祥寺南町':'기치조지미나미초',
 '泉町':'이즈미초','月島':'쓰키시마','神南':'진난','平尾':'히라오','千代田':'지요다','常磐町':'도키와초',
 '柴崎町':'시바사키초','赤羽':'아카바네','北3条西':'기타3조니시','北2条西':'기타2조니시','大通西':'오도리니시',
 '田町':'다마치',
 '南麻布':'미나미아자부','東麻布':'히가시아자부','麻布台':'아자부다이','白金台':'시로카네다이','高輪':'다카나와',
 '上大崎':'가미오사키','四谷':'요쓰야','本郷':'혼고','西浅草':'니시아사쿠사','東陽':'도요','豊崎':'도요사키',
 '島之内':'시마노우치','松山':'마쓰야마','名駅南':'메이에키미나미','寿町':'고토부키초','東大井':'히가시오이',
 '神山町':'가미야마초','天満':'덴마','中之島':'나카노시마','寿':'고토부키','高島':'다카시마','太融寺町':'다이유지초',
 '舞鶴':'마이즈루','今池':'이마이케','新栄':'신사카에','那古野':'나고노','猿楽町':'사루가쿠초','池尻':'이케지리',
 '日吉町':'히요시초','上川端町':'가미카와바타초','大宮町':'오미야초','港町':'미나토마치','馬場町':'바바초',
 '山下町':'야마시타초','神田佐久間町':'간다사쿠마초','清水':'시미즈','千日町':'센니치초','桃谷':'모모다니',
 '東小橋':'히가시코바시','住田町':'스미다초','悲田院町':'히덴인초','元町通':'모토마치도리','下山手通':'시모야마테도리',
 '亀有':'가메아리','小山':'오야마','松風町':'마쓰카제초','常盤町':'도키와초','若宮町':'와카미야초','警固':'게이고',
 '神田小川町':'간다오가와초','松尾':'마쓰오','中島町':'나카지마초','戸田町':'도다초','南越谷':'미나미코시가야',
 '田中町':'다나카초','米山':'요네야마','おもろまち':'오모로마치','銀座西':'긴자니시','東':'히가시',
 'Ward':'', '栄':'사카에','錦':'니시키','丸の内':'마루노우치','有楽町':'유라쿠초','八重洲':'야에스','日本橋':'니혼바시',
 '京橋':'교바시','銀座':'긴자','新橋':'신바시','汐留':'시오도메','浜松町':'하마마쓰초','田町':'다마치','品川':'시나가와',
 '三田':'미타','北品川':'기타시나가와','東品川':'히가시시나가와','南品川':'미나미시나가와','元麻布':'모토아자부',
 '荒田':'아라타','美原':'미하라','曾根崎':'소네자키','荒木町':'아라키초','春日':'가스가','西町':'니시마치','柳町':'야나기초',
 '兎我野町':'우가노초','東塩小路町':'히가시시오코지초','西本町':'니시혼마치','堂島浜':'도지마하마','東五反田':'히가시고탄다',
 '巣鴨':'스가모','南本町':'미나미혼마치','船場中央':'센바주오','泉崎':'이즈미자키','脇田町':'와키타초','雷門':'가미나리몬',
 '春日町':'가스가초','上原':'우에하라','鍛冶屋町':'가지야초','神田須田町':'간다스다초','太田':'오타','博多駅南':'하카타역미나미',
 '上町':'우에마치','黒崎':'구로사키','駅前町':'역앞초','堺町':'사카이마치','高槻町':'다카쓰키초','金山町':'가나야마초',
 '砂子':'스나코','長町':'나가마치','松原町':'마쓰바라초','湊':'미나토','内幸町':'우치사이와이초','阿佐谷南':'아사가야미나미',
 '二番町':'니반초','下目黒':'시모메구로','押上':'오시아게','南八幡':'미나미야하타','天久保':'아마쿠보','通町':'도리초',
 '北幸':'기타사이와이','錦糸':'긴시','上杉':'우에스기','代官山':'다이칸야마','祐天寺':'유텐지',
 '東銀座':'히가시긴자','八丁堀':'핫초보리','勝どき':'가치도키','門前仲町':'몬젠나카초','森下':'모리시타'
,'南3条':'미나미3조','北4条西':'기타4조니시','南2条':'미나미2조','西3条':'니시3조',
 '南1条':'미나미1조','北5条西':'기타5조니시','呉服町':'고후쿠초','中目黒':'나카메구로','恵比寿':'에비스',
}

# ---------------------------------------------------------------- load
print('loading master...')
df = pd.read_parquet(os.path.join(BASE, 'data/japan_fnb_master.parquet'))
print(len(df), 'rows')

print('loading raw enrichments...')
tl = [json.loads(l) for l in open(os.path.join(BASE, 'raw/tabelog_list.jsonl'))]
td = [json.loads(l) for l in open(os.path.join(BASE, 'raw/tabelog_detail.jsonl'))]
hp = [json.loads(l) for l in open(os.path.join(BASE, 'raw/hotpepper_detail.jsonl'))]
mi = [json.loads(l) for l in open(os.path.join(BASE, 'raw/michelin_detail.jsonl'))]
om = [json.loads(l) for l in open(os.path.join(BASE, 'raw/omakase.jsonl'))]
pk = [json.loads(l) for l in open(os.path.join(BASE, 'raw/pocket_concierge.jsonl'))]

TL = {r['rst_id']: r for r in tl}
TD = {r['rst_id']: r for r in td}
HP = {r['shop_id']: r for r in hp}

print('parsing addresses...')
parsed = df['address_ja'].map(split_addr)
df['p_ja'] = [x[0] for x in parsed]
df['w_ja'] = [x[1] for x in parsed]
df['t_ja'] = [x[2] for x in parsed]

# clean junk towns (english / building fragments)
def bad_town(t):
    if not t:
        return True
    if re.search(r'[A-Za-z]', t):
        return True
    if re.fullmatch(r'[0-9]{1,3}[fF]?', t):
        return True
    if len(t) < 1:
        return True
    return False

df['t_ja'] = ['' if bad_town(t) else t for t in df['t_ja']]
df['w_ja'] = ['' if re.search(r'[A-Za-z]', w or '') else (w or '') for w in df['w_ja']]

# pocket rows: derive prefecture from area_hint / keywords via learned maps
ward2pref = {}
town2pref = collections.defaultdict(collections.Counter)
for pj, wj, tj in zip(df['p_ja'], df['w_ja'], df['t_ja']):
    if pj and wj:
        ward2pref.setdefault(wj, collections.Counter())[pj] += 1
    if pj and tj:
        town2pref[tj][pj] += 1
ward2pref = {k: v.most_common(1)[0][0] for k, v in ward2pref.items()}
town2pref = {k: v.most_common(1)[0][0] for k, v in town2pref.items() if sum(v.values()) >= 2}

PK = {r['pocket_id']: r for r in pk}


def infer_pref(row):
    if row['p_ja']:
        return row['p_ja']
    pid = row.get('pocket_id')
    if isinstance(pid, str) and pid in PK:
        rec = PK[pid]
        votes = collections.Counter()
        hint = (rec.get('area_hint') or '').strip()
        if hint in ward2pref:
            votes[ward2pref[hint]] += 3
        for kw in (rec.get('keywords') or []):
            kw = kw.strip()
            if kw in town2pref:
                votes[town2pref[kw]] += 2
            if kw in ward2pref:
                votes[ward2pref[kw]] += 1
        if votes:
            return votes.most_common(1)[0][0]
    return ''


print('inferring prefectures for unaddressed rows...', flush=True)
cols = ['p_ja', 'pocket_id']
df['p_inf'] = [infer_pref({'p_ja': a, 'pocket_id': b}) for a, b in zip(df['p_ja'].tolist(), df['pocket_id'].tolist())]
print('  resolved', (df['p_inf'] != '').sum(), '/', len(df), flush=True)
df['pref_key'] = [JA2KEY.get(p, '') for p in df['p_inf']]
df.loc[df['pref_key'] == '', 'pref_key'] = df.loc[df['pref_key'] == '', 'pref'].fillna('')
print('  still unknown', (df['pref_key'] == '').sum())

# ---------------------------------------------------------------- per-row fields
records = []
unknown_pref = 0

def mid_bucket(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return 0
    if v < 3000:
        return 1
    if v < 8000:
        return 2
    if v < 15000:
        return 3
    if v < 30000:
        return 4
    return 5


def award_bits(award):
    """(tier, short text) — tier 1 백명점, 2 브론즈, 3 실버/골드."""
    if not isinstance(award, str) or not award.strip():
        return 0, ''
    a = award
    tier = 1
    if 'Gold' in a:
        tier = 3
    elif 'Silver' in a:
        tier = 3
    elif 'Bronze' in a:
        tier = 2
    parts = []
    m = re.search(r'Tabelog Award (\d{4}) (Gold|Silver|Bronze)', a)
    if m:
        parts.append('타베로그 어워드 %s %s' % (m.group(1), {'Gold':'골드','Silver':'실버','Bronze':'브론즈'}[m.group(2)]))
    hyaku = sorted(set(re.findall(r'(\d{4})\s*선정 가게', a)), reverse=True)
    if hyaku:
        parts.append('백명점 %s' % hyaku[0])
    return tier, ' · '.join(parts)


def clean_text(t, limit=400):
    if not isinstance(t, str):
        return ''
    t = t.replace('\\u', '\\u')
    t = re.sub(r'\s+', ' ', t).strip()
    return t[:limit]


NAME_PREF2RID = {}
for _c in TL.values():
    _nm = _c.get('name_ko')
    if _nm:
        NAME_PREF2RID.setdefault((_nm, _c.get('pref')), _c['rst_id'])

print('building records...', flush=True)
for n, row in enumerate(df.itertuples(index=False)):
    if n % 5000 == 0:
        print('  ', n, flush=True)
    r = row._asdict()
    tl_rec = None
    url = r.get('tabelog_url')
    rid = ''
    if isinstance(url, str):
        m = re.search(r'/(\d{8})/?$', url)
        if m:
            rid = m.group(1)
    if not rid:
        nm = r.get('name_ko') or r.get('name_ja')
        if isinstance(nm, str):
            rid = NAME_PREF2RID.get((nm, r.get('pref')), '')
    tl_rec = TL.get(rid) if rid else None
    td_rec = TD.get(rid) if rid else None
    hp_id = r.get('hotpepper_id')
    hp_rec = HP.get(hp_id) if isinstance(hp_id, str) else None

    name_ja = clean_text(r.get('name_ja'), 120) or ''
    name_ko = clean_text(r.get('name_ko'), 120) or ''

    genre_src = r.get('genre_ja')
    if not isinstance(genre_src, str) or not genre_src.strip():
        if tl_rec and tl_rec.get('genre_ko'):
            genre_src = tl_rec['genre_ko']
        elif hp_rec and hp_rec.get('genre'):
            genre_src = hp_rec['genre']
        elif r.get('michelin_cuisine'):
            genre_src = r['michelin_cuisine']
    gidx = genre_idx(genre_src)
    genre_label = genre_src if (isinstance(genre_src, str) and genre_src.strip()) else ''
    if gidx == 13:
        # second pass: michelin cuisine, then keywords in the name / description
        for alt in (r.get('michelin_cuisine'), (name_ja or '') + ' ' + (name_ko or ''),
                    str(r.get('onepick_desc') or '')[:120], str(r.get('tabelog_award') or '')[:60]):
            if isinstance(alt, str) and alt.strip():
                g2 = genre_idx(alt)
                if g2 != 13:
                    gidx = g2
                    break

    # coordinates / address
    lat = r.get('lat'); lng = r.get('lng')
    if (lat is None or (isinstance(lat, float) and math.isnan(lat))) and td_rec and td_rec.get('lat'):
        lat, lng = td_rec['lat'], td_rec['lng']
    if (lat is None or (isinstance(lat, float) and math.isnan(lat))) and hp_rec and hp_rec.get('lat'):
        lat, lng = hp_rec['lat'], hp_rec['lng']
    addr = r.get('address_ja')
    if not isinstance(addr, str) or not addr.strip():
        for src in (td_rec, hp_rec):
            if src and isinstance(src.get('address_ja') or src.get('address'), str):
                addr = src.get('address_ja') or src.get('address')
                break
    addr = clean_text(addr, 200)

    pref_ja = r.get('p_inf') or ''
    ward_ja = r.get('w_ja') or ''
    town_ja = r.get('t_ja') or ''
    if (not ward_ja or not town_ja) and addr:
        p2, w2, t2, _ = split_addr(addr)
        ward_ja = ward_ja or w2
        town_ja = town_ja or ('' if bad_town(t2) else t2)
        pref_ja = pref_ja or p2
    pref_key = r.get('pref_key') or ''
    if not pref_key and pref_ja:
        pref_key = JA2KEY.get(pref_ja, '')
    if not pref_key:
        pref_key = 'etc'
        unknown_pref += 1

    pref_ko = PREF_KO.get(pref_key, ('', '지역 미상'))[1] if pref_key in PREF_KO else '지역 미상'
    pref_ja_full = PREF_KO[pref_key][0] if pref_key in PREF_KO else pref_ja

    ward_ko = WARD_KO.get(ward_ja, '')
    town_ko = TOWN_KO.get(town_ja, '')

    # price
    bucket = mid_bucket(r.get('budget_mid_jpy'))
    budget_txt = clean_text(r.get('tabelog_dinner_budget') or '', 80)
    if hp_rec and hp_rec.get('budget_dinner'):
        budget_txt = budget_txt or '저녁 ' + clean_text(hp_rec['budget_dinner'], 40)
    if not budget_txt and r.get('omakase_price'):
        budget_txt = clean_text(r['omakase_price'], 40)
    price_ko = ['미상', '~3천엔', '3~8천엔', '8~15천엔', '15~30천엔', '3만엔~'][bucket]

    # awards
    mi_stars = r.get('michelin_stars')
    mi_award = r.get('michelin_award')
    mi_bits = 0
    mi_txt = ''
    if isinstance(mi_award, str) and mi_award.strip():
        if mi_award == '3스타': mi_bits = 5
        elif mi_award == '2스타': mi_bits = 4
        elif mi_award == '1스타': mi_bits = 3
        elif mi_award == '빕구르망': mi_bits = 2
        elif mi_award == '셀렉션': mi_bits = 0  # selection only: no star signal, keep text
        mi_txt = '미쉐린 ' + mi_award
    aw_tier, aw_txt = award_bits(r.get('tabelog_award'))

    # reservation / links
    reserve_url = clean_text(r.get('reserve_url') or '', 300)
    reserve_platform = r.get('reserve_platform') or ''
    if not reserve_url and hp_rec and hp_rec.get('reserve_url'):
        reserve_url = hp_rec['reserve_url']
        reserve_platform = 'Hot Pepper'
    if not reserve_url and r.get('omakase_id'):
        reserve_url = 'https://omakase.in/r/%s' % r['omakase_id']
        reserve_platform = 'OMAKASE'
    tabelog_url = ''
    if rid:
        tabelog_url = 'https://tabelog.com/%s/%s/%s/%s/' % (
            r.get('pref') or 'tokyo',
            (tl_rec or {}).get('lv2') or '',
            (tl_rec or {}).get('lv3') or '',
            rid)
        tabelog_url = re.sub(r'//+', '/', tabelog_url).replace('https:/', 'https://')
    elif isinstance(url, str):
        tabelog_url = url
    michelin_url = clean_text(r.get('michelin_url') or '', 300)
    if michelin_url.startswith('/'):
        michelin_url = 'https://guide.michelin.com' + michelin_url
    if not michelin_url:
        for m2 in mi:
            if m2.get('name') and name_ja and m2['name'].split('／')[0].strip() == name_ja:
                michelin_url = 'https://guide.michelin.com' + m2['url'] if m2['url'].startswith('/') else m2['url']
                break
    hotpepper_url = 'https://www.hotpepper.jp/str%s/' % hp_id if isinstance(hp_id, str) and hp_id else ''
    omakase_url = 'https://omakase.in/r/%s' % r['omakase_id'] if r.get('omakase_id') else ''
    pocket_url = clean_text(r.get('pocket_url') or '', 300)

    # flags: bit0 book, bit1 wait, bit2 franchise, 8-10 michelin, 11-12 tabelog award, 13-15 sources
    book = 1 if (reserve_url or (isinstance(r.get('tabelog_reserve_status'), str) and '예약' in r['tabelog_reserve_status'])) else 0
    wait = 1 if (isinstance(r.get('tabelog_reserve_status'), str) and ('불가' in r['tabelog_reserve_status'] or '없' in r['tabelog_reserve_status'])) else 0
    flags = (book & 1) | ((wait & 1) << 1) | (int(mi_bits) << 8) | (int(aw_tier) << 11) | (min(7, int(r.get('n_sources') or 1)) << 13)

    # photos
    img = ''
    if tl_rec and tl_rec.get('photo_url'):
        img = tl_rec['photo_url']
    elif hp_rec and hp_rec.get('photos'):
        img = hp_rec['photos'][0]
    if not img and mi_bits:
        for m2 in mi:
            if m2.get('name') and name_ja and m2['name'].split('／')[0].strip() == name_ja and m2.get('photos'):
                img = m2['photos'][0]
                break

    rating = r.get('tabelog_rating')
    rating = 0 if (rating is None or (isinstance(rating, float) and math.isnan(rating))) else round(float(rating), 2)
    reviews = r.get('tabelog_reviews')
    reviews = 0 if (reviews is None or (isinstance(reviews, float) and math.isnan(reviews))) else int(reviews)
    pop = round(float(r.get('popularity_score') or 0), 1)
    sens = round(float(r.get('sensitivity_score') or 0), 1)
    clips = r.get('onepick_clips')
    clips = 0 if (clips is None or (isinstance(clips, float) and math.isnan(clips))) else int(clips)

    display_name = name_ko or name_ja
    town_label = town_ko or town_ja or ''

    extra = {'j': name_ja}
    if name_ko and name_ko != name_ja:
        extra['j'] = name_ja
    else:
        extra.pop('j', None)
    if ward_ja: extra['w'] = ward_ko or ward_ja
    if ward_ja: extra['wj'] = ward_ja
    if town_ja: extra['t'] = town_ja
    if isinstance(genre_label, str) and genre_label.strip(): extra['g'] = clean_text(genre_label, 40)
    if mi_txt: extra['mi'] = mi_txt
    if aw_txt: extra['aw'] = aw_txt
    if r.get('phone'): extra['p'] = clean_text(str(r['phone']).split('레스토랑')[0], 40)
    hours = r.get('hours') or (td_rec or {}).get('hours') or (hp_rec or {}).get('hours')
    if isinstance(hours, str) and hours.strip(): extra['h'] = clean_text(hours, 220)
    closed = r.get('closed_days') or (td_rec or {}).get('closed_days') or (hp_rec or {}).get('closed')
    if isinstance(closed, str) and closed.strip(): extra['c'] = clean_text(closed, 80)
    seats = r.get('seats') or (hp_rec or {}).get('seats')
    if isinstance(seats, str) and seats.strip(): extra['s'] = clean_text(seats, 40)
    pr = r.get('private_room') or (hp_rec or {}).get('private_room')
    if isinstance(pr, str) and pr.strip(): extra['pr'] = clean_text(pr, 40)
    if budget_txt: extra['b'] = budget_txt
    if tabelog_url: extra['tu'] = tabelog_url
    if michelin_url: extra['mu'] = michelin_url
    if hotpepper_url: extra['hu'] = hotpepper_url
    if omakase_url: extra['ou'] = omakase_url
    if pocket_url: extra['pu'] = pocket_url
    if r.get('onepick_desc'): extra['od'] = clean_text(r['onepick_desc'], 240)
    st = r.get('station_ko') or ''
    if isinstance(st, str) and st.strip(): extra['st'] = clean_text(st.strip(), 30)
    if reserve_platform: extra['rp'] = clean_text(str(reserve_platform), 20)
    if clips: extra['k'] = clips
    extra['n'] = int(r.get('n_sources') or 1)

    rec = [display_name, gidx, town_label, (None if (lat is None or (isinstance(lat, float) and math.isnan(lat))) else round(float(lat), 5)),
           (None if (lng is None or (isinstance(lng, float) and math.isnan(lng))) else round(float(lng), 5)),
           rating, reviews, bucket, pop, sens, flags, 0, '', addr, img, img, '', reserve_url, extra]
    records.append({'pref': pref_key, 'pref_ja': pref_ja_full, 'pref_ko': pref_ko,
                    'ward': ward_ja, 'ward_ko': ward_ko, 'town': town_ja, 'town_ko': town_ko,
                    'rec': rec, 'mi': int(mi_bits), 'aw': int(aw_tier), 'rating': rating,
                    'reviews': reviews, 'sens': sens, 'clips': clips, 'lat': rec[3], 'lng': rec[4]})

print('records built:', len(records), 'unknown pref:', unknown_pref)
df.to_parquet(os.path.join(BASE, 'work/master_enriched.parquet'))
with open(os.path.join(BASE, 'work/records.json'), 'w') as f:
    json.dump(records, f, ensure_ascii=False)
print('saved intermediate')
