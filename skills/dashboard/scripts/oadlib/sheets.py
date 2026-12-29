"""Read the spreadsheet people already keep: CSV, Excel, or a shared Google Sheet link."""

import csv
import io
import re
import unicodedata
import zipfile
from datetime import date, datetime, timedelta
from itertools import zip_longest
from pathlib import Path
from statistics import median_high
from xml.etree import ElementTree

from . import Oops, net, recipes

# Month names as people write them, by month. A short form is the start of a name.
_MONTHS = (
    "january januar janvier januari enero gennaio janeiro styczeń stycznia ocak январь января січень січня มกราคม ม.ค. يناير",
    "february februar février februari febrero febbraio fevereiro luty lutego şubat февраль февраля лютий лютого กุมภาพันธ์ ก.พ. فبراير",
    "march märz maerz mars marzo março maart mrt maret marzec marca mart март марта березень березня มีนาคม มี.ค. مارس",
    "april avril abril aprile kwiecień kwietnia nisan апрель апреля квітень квітня เมษายน เม.ย. أبريل ابريل",
    "may mai mayo maggio maio mei maj maja mayıs май мая травень травня พฤษภาคม พ.ค. مايو",
    "june juni juin junio giugno junho czerwiec czerwca haziran июнь июня червень червня มิถุนายน มิ.ย. يونيو",
    "july juli juillet julio luglio julho lipiec lipca temmuz июль июля липень липня กรกฎาคม ก.ค. يوليو",
    "august août agosto augustus augusti agustus sierpień sierpnia ağustos август августа серпень серпня สิงหาคม ส.ค. أغسطس",
    "september septembre septiembre setiembre settembre setembro sept. wrzesień września eylül сентябрь сентября вересень вересня กันยายน ก.ย. سبتمبر",
    "october oktober octobre octubre ottobre outubro październik października ekim октябрь октября жовтень жовтня ตุลาคม ต.ค. أكتوبر",
    "november novembre noviembre novembro listopad listopada kasım ноябрь ноября พฤศจิกายน พ.ย. نوفمبر",
    "december dezember décembre diciembre dicembre dezembro desember grudzień grudnia aralık декабрь декабря грудень грудня ธันวาคม ธ.ค. ديسمبر",
)
_ZEROS = (0x0660, 0x06F0, 0x0966, 0x0E50, 0xFF10)  # Arabic, Persian, Hindi, Thai and full-width digits.
_DIGITS = {zero + n: str(n) for zero in _ZEROS for n in range(10)} | {0x066B: ".", 0x066C: ",", 0x200E: None, 0x200F: None, 0x061C: None}
# A weekday in front of a date, "lun. 28/12". Tried only when the date cannot be read with it.
_WEEKDAYS = ("mo|di|mi|do|fr|sa|so|lun|mar|mer|jeu|ven|sam|dim|mi[eé]|jue|vie|s[aá]b|dom|seg|ter|qua|qui|sex|gio|ma|wo|vr|za|zo|пн|вт|ср|чт|пт|сб|вс|пон|вто|сре|чет|пят|суб|вос"
             "|pon|wt|śr|czw|pt|sob|nie|pzt|sal|çar|per|cum|cmt|paz|sen|sel|rab|kam|jum|min|t[2-7]|cn")
_DATE_HEAD = re.compile(r"date|day|time|日期|日付|時間|时间|fecha|datum|data|天|날짜|일자|дата|ngày|tanggal|tarih|วันที่|التاريخ", re.IGNORECASE)
_NOT_ADDED = re.compile(r"(?<![a-z])(?:rates?|ratios?|avg|average|mean|prices?|ratings?|scores?|temp|temperature|weight)(?![a-z])|%"
                        r"|率|平均|單價|单价|評分|评分|體重|体重|溫度|温度|単価"
                        r"|가격|단가|평균|체중|몸무게|온도|평점|(?<!\w)(?:precio|preis|gewicht|durchschnitt|prix|poids|moyenne|peso|prezzo|preço|media|média|promedio|цена|вес|средн\w*|giá|cân nặng|harga|berat|fiyat|kilo|cena|waga|prijs|ราคา|น้ำหนัก|سعر|وزن)(?!\w)", re.IGNORECASE)
_LEVEL = re.compile(r"(?<![a-z])(?:balance|stock|cumulative|running total)(?![a-z])|餘額|余额|庫存|库存|残高|累計|累计|累積|累积|잔액|잔고|재고|누적|(?<!\w)(?:saldo|kontostand|bestand|solde|остаток|баланс|số dư|stok|bakiye|ยอดคงเหลือ|الرصيد)(?!\w)", re.IGNORECASE)
# These can be a running total or the new ones of each day. The numbers tell which.
_CROWD = re.compile(r"follower|subscriber|member|(?<![a-z])(?:fans|stars)(?![a-z])|粉絲|粉丝|訂閱|订阅|會員|会员|フォロワー|登録者|팔로워|구독자|seguidores|abonnenten|abonnés|iscritti|подписчик|người theo dõi|pengikut|takipçi|ผู้ติดตาม|متابع", re.IGNORECASE)
_FRESH = re.compile(r"(?<![a-z])(?:new|gained|net|daily)(?![a-z])|新增|增加|新規", re.IGNORECASE)
_PRICE = re.compile(r"(?<![a-z])prices?(?![a-z])", re.IGNORECASE)
_ITEM = re.compile(r"(?<![a-z])(?:items?|products?|description|category|store|shop|merchant|payee)(?![a-z])|品項|品项|項目|项目|商品|類別|类别|分類|分类|店家", re.IGNORECASE)
_TOTAL = re.compile(r"(?<![a-z])(?:total|subtotal|sum|average|avg)(?![a-z])|合計|合计|小計|小计|總計|总计|平均|합계|총계|소계|(?<!\w)(?:summe|gesamt|suma|soma|somme|totale|итого|всего|tổng|jumlah|toplam|razem|totaal|รวม|المجموع|الإجمالي)(?!\w)", re.IGNORECASE)
_STATUS = re.compile(r"^(?:(?:payment|financial|order)?\s*status|狀態|状态|付款狀態|付款状态|상태|결제 ?상태|ステータス|estado|statut|stato|статус|trạng thái|durum)$", re.IGNORECASE)
_FAILED = re.compile(r"^(?:fail|cancel|void|declin|expired|失敗|失败|取消|已取消|キャンセル|실패|취소|fallid|cancelad|falha|storn|fehlgeschlagen|abgebrochen|échou|annul|annullat|fallit|отмен|неуда|hủy|thất bại|gagal|batal|iptal|başarısız)", re.IGNORECASE)
_ITEMS = re.compile(r"publish|發佈|發布|发布|公開日", re.IGNORECASE)  # One row per video, not per day.
_LOOKS = re.compile(r"^[^\w\s#]{0,4}\d[\d.,\s]*[^\d]{0,8}$")
# Numbers that name something. Adding them up would be nonsense.
_NAMES = re.compile(r"(?<![a-z])(?:id|ids|zip|postal|postcode|phone|tel|mobile|sku|barcode|year|week|month)(?![a-z])"
                    r"|(?:order|invoice|receipt|transaction|account|customer)\s*(?:no\.?|number|#)(?![a-z])"
                    r"|(?<!\w)(?:nr|nº|n°|rechnungsnr|código postal|plz|teléfono|téléphone|telefon|jahr|woche|monat|año|semana|mes|ano|mês|année|semaine|mois)(?!\w)|번호|전화|우편"
                    r"|編號|编号|單號|单号|電話|电话|手機|手机|郵遞|邮编|統編|番号|年份|週次|周次", re.IGNORECASE)
# Colour is a judgement. Only give one where nearly everybody would agree.
_LESS = re.compile(r"cost|expense|spen[dt]|spending|debt|complaint|refund|花費|花费|支出|成本|開銷|开销|費用|费用|退款|負債|経費|出費|비용|지출|환불|gasto|coste|kosten|ausgaben|dépense|coût|spes[ae]|despesa|custos?(?!m)|расход|затрат|chi phí|chi tiêu|biaya|pengeluaran|gider|harcama|koszt|wydatk|ค่าใช้จ่าย|المصروفات", re.IGNORECASE)
_MORE = re.compile(r"sale|revenue|income|order|customer|visitor|booking|profit|view|follower|subscriber|download|signup|step|savings"
                   r"|業績|业绩|營收|营收|營業額|营业额|銷售|销售|收入|訂單|订单|客人|來客|訪客|访客|獲利|利润|粉絲|粉丝|步數|步数|売上|来客|存款|매출|판매|수입|주문|방문자|고객|(?<!in)venta|ingreso|pedido|visita|umsatz|einnahme|bestellung|besucher|vente|chiffre d.affaires|recette|commande|visiteur|vendit|incass|ordini|venda|receita|faturamento|выручк|продаж|доход|заказ|doanh thu|đơn hàng|penjualan|pendapatan|pesanan|satış|gelir|ciro|sipariş|sprzedaż|przych|zamówie|omzet|verkoop|ยอดขาย|รายได้|المبيعات|الإيرادات", re.IGNORECASE)
_UNIT = re.compile(r"^(.+?)\s*[(（\[]\s*([^()（）\[\]]{1,8})\s*[)）\]]$")
_CODES = {"usd": "USD", "$": "USD", "us$": "USD", "eur": "EUR", "€": "EUR", "gbp": "GBP", "£": "GBP", "jpy": "JPY", "twd": "TWD", "ntd": "TWD",
          "nt$": "TWD", "新台幣": "TWD", "台幣": "TWD", "cny": "CNY", "rmb": "CNY", "人民币": "CNY", "日圓": "JPY", "円": "JPY"}


def _google(url):
    match = re.match(r"https://docs\.google\.com/spreadsheets/d/(?!e/)([\w-]+)", url)
    if not match:
        return url
    tab = re.search(r"[#&?]gid=(\d+)", url)
    return f"https://docs.google.com/spreadsheets/d/{match[1]}/export?format=csv" + (f"&gid={tab[1]}" if tab else "")


def _load(where):
    if re.match(r"https?://", where):
        if not where.startswith("https://"):
            raise Oops("Use an https link.")
        google = net.allowed(where) == "docs.google.com"
        try:
            hosts = recipes.get("csv")["hosts"] if google else None
            raw = net.fetch(_google(where), follow=True, hosts=hosts)
        except net.Refused:
            if google:
                raise Oops("Google did not hand over the sheet. In the sheet: Share, General access, "
                           "'Anyone with the link', Viewer. Tell them this makes it readable by anyone who has the link. "
                           "If they do not want that, use File, Download, CSV and point to the file.") from None
            raise
        if raw.lstrip()[:15].lower().startswith((b"<!doctype", b"<html")):
            raise Oops("That link opens a web page, not a sheet. For Google Sheets, set Share to 'Anyone with the link', "
                       "or download the sheet as CSV and point to the file.")
        return raw
    path = Path(where).expanduser()
    try:
        if path.stat().st_size > net.LIMIT:
            raise Oops("That file is larger than 16 MB. Export only the date and number columns.")
        return path.read_bytes()
    except FileNotFoundError:
        raise Oops(f"There is no file at {path}.") from None
    except (PermissionError, IsADirectoryError):
        raise Oops(f"{path} cannot be opened. If it is open in Excel, close it and try again.") from None


def _excel_cell(cell, tag, shared, dated):
    value, kind = cell.find(tag + "v"), cell.get("t")
    if kind == "inlineStr":
        return "".join(t.text or "" for t in cell.iter(tag + "t"))
    if value is None or value.text is None or kind == "e":
        return ""
    if kind == "s":
        return shared[int(value.text)]
    if cell.get("s") in dated and kind in (None, "n"):
        return (datetime(1899, 12, 30) + timedelta(days=float(value.text))).date().isoformat()
    return value.text


def _excel(raw):
    """The first sheet of an .xlsx, which is a zip of XML."""
    tag = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as book:
            if sum(info.file_size for info in book.infolist()) > 20 * net.LIMIT:
                raise Oops("That workbook is too large. Save the sheet as CSV.")
            names = book.namelist()

            def parse(name):
                text = book.read(name)
                if b"<!DOCTYPE" in text or b"<!ENTITY" in text:
                    raise Oops("That workbook has an unusual format. Save the sheet as CSV.")
                return ElementTree.fromstring(text)

            shared = []
            if "xl/sharedStrings.xml" in names:
                shared = ["".join(t.text or "" for t in item.iter(tag + "t")) for item in parse("xl/sharedStrings.xml")]
            dated = set()
            if "xl/styles.xml" in names:
                styles = parse("xl/styles.xml")
                custom = {f.get("numFmtId"): f.get("formatCode", "") for f in styles.iter(tag + "numFmt")}
                cells = styles.find(tag + "cellXfs")
                for index, style in enumerate(cells if cells is not None else []):
                    code = style.get("numFmtId", "0")
                    plain = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', "", custom.get(code, ""))
                    if 14 <= int(code) <= 22 or re.search("[ymd]", plain, re.IGNORECASE):
                        dated.add(str(index))
            sheets = sorted((n for n in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)),
                            key=lambda n: int(re.search(r"\d+", n)[0]))
            rows = []
            for row in parse(sheets[0]).iter(tag + "row"):
                line = {}
                for cell in row.iter(tag + "c"):
                    letters = re.match("[A-Z]+", cell.get("r", "A"))[0]
                    column = 0
                    for letter in letters:
                        column = column * 26 + ord(letter) - 64
                    line[column - 1] = _excel_cell(cell, tag, shared, dated)
                rows.append([line.get(i, "") for i in range(max(line) + 1)] if line else [])
            return rows
    except (zipfile.BadZipFile, KeyError, IndexError, ElementTree.ParseError, ValueError, OverflowError):
        raise Oops("That Excel file could not be read. Save the sheet as CSV and point to that.") from None


def table(where):
    raw = _load(where)
    if raw[:4] == b"PK\x03\x04":
        return _excel(raw)
    if raw[:4] == b"\xd0\xcf\x11\xe0":
        raise Oops("That is an old .xls file (or a locked one). Save it as .xlsx or CSV.")
    for encoding in ("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", "utf-8-sig", "cp950", "gb18030", "shift_jis", "cp1252"):
        try:
            text = raw.decode(encoding)
            break
        except (UnicodeDecodeError, UnicodeError):
            continue
    else:
        raise Oops("The text in that file could not be read. Save it again as CSV UTF-8.")
    head = "\n".join(text.splitlines()[:5])
    mark = "\t" if all("\t" in line for line in head.splitlines()[-3:]) else max(",;\t", key=head.count)
    return list(csv.reader(io.StringIO(text), delimiter=mark))


_SIGNS = {"$": "USD", "US$": "USD", "NT$": "TWD", "HK$": "HKD", "AU$": "AUD", "CA$": "CAD", "S$": "SGD", "R$": "BRL", "€": "EUR", "£": "GBP",
          "¥": "JPY", "￥": "JPY", "₩": "KRW", "₹": "INR", "฿": "THB", "₫": "VND", "RP": "IDR", "ZŁ": "PLN", "₺": "TRY", "₪": "ILS", "₽": "RUB", "₴": "UAH", "₱": "PHP", "KČ": "CZK", "원": "KRW", "บาท": "THB", "NTD": "TWD", "RMB": "CNY", "円": "JPY",
          **{c: c for c in ("USD", "EUR", "TWD", "JPY", "CNY", "GBP", "KRW", "VND", "IDR", "CHF", "BRL", "PLN", "SEK", "NOK", "DKK", "INR", "THB", "HKD", "SGD")}}
_SIGN = r"(?:NT|US|HK|AU|CA|S|R)?[$€£¥￥₩₹฿₫₺₪₽₴₱]|NTD|USD|EUR|TWD|JPY|CNY|GBP|RMB|KRW|VND|IDR|CHF|BRL|PLN|SEK|NOK|DKK|INR|THB|HKD|SGD|Rp|zł|Kč|kr|원|บาท|円"
_TAIL = "kgs?|lbs?|km|cm|mm|ml|g|hrs?|hours?|mins?|minutes?|h|steps|公斤|公里|小時|小时|分鐘|分钟|步|杯|人|次|件|個|个|本|回"
_LARGE = {"K": 1e3, "M": 1e6, "萬": 1e4, "万": 1e4}


def _digits(text):
    """The number in a cell without its currency or unit, and whether brackets made it negative."""
    bare = re.sub(r"[\s\u00a0]|(?<=\d)['\u2019](?=\d{3})", "", text.translate(_DIGITS).replace("\u2212", "-"))
    negative = bool(re.fullmatch(r"\(.+\)", bare))
    bare = re.sub(rf"^([-+]?)(?:{_SIGN})\.?(?=[-\d])", r"\1", bare.strip("()"), flags=re.IGNORECASE)
    return re.sub(rf"(?<=\d)(?:{_SIGN}|{_TAIL}|[A-Z]{{3}}|[元%])\.?$", "", bare, flags=re.IGNORECASE).lstrip("+"), negative


def _dots(cells, title):
    """Whether 1.150 in this column is one thousand one hundred and fifty, as in most of Europe, Brazil or Vietnam. And whether that is certain."""
    bare = [b for b in (_digits(c)[0] for c in cells) if "." in b]
    grouped = [b for b in bare if re.fullmatch(r"-?[1-9]\d{0,2}(?:\.\d{3})+", b)]
    certain = any(re.fullmatch(r"-?\d{1,3}(?:\.\d{3})+,\d+|-?\d{1,3}(?:\.\d{3}){2,}", b) for b in bare)
    if certain and all(b in grouped or "," in b for b in bare):
        return True, True
    return len(grouped) >= 3 and len(grouped) == len(bare) and not _NOT_ADDED.search(title), False


def _amount(text):
    """'NT$1,200' -> 1200, '-$12.50' and '($12.50)' -> -12.5, '1.234,50' -> 1234.5, 'closed' -> None"""
    bare, negative = _digits(text)
    times = _LARGE.get(bare[-1:], 1)
    bare = bare[:-1] if times > 1 else bare
    if re.fullmatch(r"-?\d{1,3}(?:\.\d{3})+,\d+|-?\d+,\d{1,2}|-?0,\d+", bare):
        bare = bare.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}(?:,\d{2,3})*,\d{3}(?:\.\d+)?", bare):
        bare = bare.replace(",", "")
    if not re.fullmatch(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?", bare):
        return None
    value = float(bare) * (-1 if negative else 1)
    value = round(value * times, 6) if times > 1 else value
    return int(value) if value == int(value) else value


_MAINLAND = re.compile("[营销业额单费访订类时间计进]")  # Written only in Simplified Chinese, so ¥ is yuan and not yen.


def _cell_unit(cells, head=""):
    """The unit when most cells carry the same one: '$950.00' -> currency:USD, '3.2%' -> %"""
    found = []
    for cell in cells:
        bare = re.sub(r"[\s\u00a0()+\u2212-]", "", cell).upper()
        sign = re.match(_SIGN, bare, re.IGNORECASE) or re.search(rf"(?<=[\d.,])(?:{_SIGN}|%|{_TAIL})$", bare, re.IGNORECASE)
        found.append(sign[0] if sign else "")
    best = max(sorted(set(found)), key=found.count, default="")
    if not best or found.count(best) <= 0.6 * len(found):
        return ""
    if best in "¥￥" and (_MAINLAND.search(head) or any(re.search(r"\.\d", c) for c in cells)):
        return "currency:CNY"
    return "currency:" + _SIGNS[best] if best in _SIGNS else best.lower()


def _month(word):
    word = _plainer(word.rstrip("."))
    found = [i + 1 for i, names in enumerate(_MONTHS) if len(word) >= 3 and any(n.startswith(word) for n in _plainer(names).split())]
    return found[0] if len(found) == 1 else None


def _plainer(text):
    """Without accents: 'Déc' -> 'dec'"""
    return re.sub("[\u0300-\u036f]", "", unicodedata.normalize("NFD", text.lower()))


_WEEKDAY = "(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*"


def _parts(text):
    """Read one date cell, also "Mon 12/28", "Dec 28th", "2026-W52" and the first day of "12/21-12/27"."""
    text = re.sub(r"(?:T|\s*(?:上午|下午|午前|午後|오전|오후)\s*|[\s,]+(?:à |a las |um |в )?)\d{1,2}[:時时시]\d{0,2}.*$", "", text.translate(_DIGITS).strip()).rstrip(", ")
    text = re.sub(r"\s*[(（]?(?:(?:週|周|星期|禮拜)[一二三四五六日天]|[日月火水木金土월화수목금토일]曜日|[월화수목금토일]요일)[)）]?$|\s*[(（][日月火水木金土一二三四五六天월화수목금토일][)）]$", "", text)
    text = re.sub(rf"(?i)^{_WEEKDAY}\.?,?\s+|\s*[(（]?(?<![a-z]){_WEEKDAY}\.?[)）]?$", "", text)
    text = re.sub(r"(?i)(\d)(?:st|nd|rd|th)(?![a-z])", r"\1", text)
    if match := re.fullmatch(r"(\d{4})-?\s?W(\d{1,2})", text, re.IGNORECASE):
        first = date(int(match[1]), 1, 4)
        monday = first - timedelta(days=first.weekday()) + timedelta(weeks=int(match[2]) - 1)
        return monday.year, monday.month, monday.day, "mdy"
    for shape in (r"(\d{1,2}/\d{1,2})-\d{1,2}/\d{1,2}", r"([A-Za-z]{3,9}\.? \d{1,2})\s?[-–]\s?\d{1,2}", r"(.+?)\s*(?:[–—~〜～至]|\s-\s|\sto\s)\s*.+"):
        if (match := re.fullmatch(shape, text)) and (start := _plain(match[1])):
            return start
    return _plain(text) or _plain(re.sub(rf"(?i)^(?:{_WEEKDAYS})[^\W\d]*\.?,?\s+|\s*[(（](?:{_WEEKDAYS})[^\W\d]*\.?[)）]$", "", text))


_LETTERS = r"[^\W\d_][^\d\s,/()-]{1,14}"  # A month or weekday in any alphabet.


def _western(year):
    return year + 2000 if year < 100 else year - 543 if 2443 < year < 2700 else year  # Thailand writes 2569 for 2026.


def _plain(text):
    """(year, a, b, order). Year is None when it is not written. Order is None when only the whole column can tell day from month."""
    if match := re.fullmatch(r"(民國|民国|令和|R)?\s*(\d{1,4}|元)\s*[-/.年년]\s*(\d{1,2})\s*[-/.月월]\s*(\d{1,2})\s*[日일.]?", text):
        era, year = match[1], 1 if match[2] == "元" else int(match[2])
        if era or 100 < year < 200 or year > 999:  # Taiwan counts from 1912, Japan's Reiwa from 2019.
            return _western(year + (2018 if era in ("令和", "R") else 1911 if era or year < 200 else 0)), int(match[3]), int(match[4]), "mdy"
    if match := re.fullmatch(r"(\d{4})(\d{2})(\d{2})", text):
        return int(match[1]), int(match[2]), int(match[3]), "mdy"
    if match := re.fullmatch(r"(\d{1,2})([-/.]\s?)(\d{1,2})[-/.]\s?(\d{4}|\d{2})\.?", text):
        year, first, second = _western(int(match[4])), int(match[1]), int(match[3])
        if match[2].startswith(".") and second <= 12:  # 03.04.2026 is only ever written day first.
            return year, second, first, "mdy"
        return year, first, second, None
    return _optional_year(text)


def _optional_year(text):
    """Month names and short month/day forms may rely on the sheet's reporting year."""
    if match := re.fullmatch(r"(\d{1,2})\s+(?:thg|tháng)\s+(\d{1,2})(?:,?\s+(?:năm\s+)?(\d{4}))?", text, re.IGNORECASE):
        return int(match[3]) if match[3] else None, int(match[2]), int(match[1]), "mdy"
    if match := re.fullmatch(rf"(?:{_LETTERS},?\s+)?(\d{{1,2}})(?:er|[.ºª°])?[-\s]*(?:de\s+)?({_LETTERS})(?:[-,\s]+(?:del?\s+)?(\d{{4}}|\d{{2}}))?(?:\s*[гр]\.?)?", text):
        month = _month(match[2])
        return (_western(int(match[3])) if match[3] else None, month, int(match[1]), "mdy") if month else None
    if match := re.fullmatch(rf"(?:{_LETTERS},?\s+)?({_LETTERS})\s+(\d{{1,2}})(?:,?\s+(\d{{4}}))?", text):
        month = _month(match[1])
        return (_western(int(match[3])) if match[3] else None, month, int(match[2]), "mdy") if month else None
    if match := re.fullmatch(r"(\d{1,2})/(\d{1,2})", text):
        return None, int(match[1]), int(match[2]), None
    if match := re.fullmatch(r"(\d{1,2})\s*[月월]\s*(\d{1,2})\s*[日일]?", text):
        return None, int(match[1]), int(match[2]), "mdy"
    return None


def _dates(texts, order, today):
    parts = [_parts(t) if t.strip() else None for t in texts]
    unsure = [p for p in parts if p and p[3] is None]
    if unsure and order not in ("dmy", "mdy"):
        day_first, month_first = any(p[1] > 12 for p in unsure), any(p[2] > 12 for p in unsure)
        if day_first == month_first:
            sample = next(t for t, p in zip(texts, parts) if p and p[3] is None)
            raise Oops(f"Dates like {sample} could be day first or month first. Ask them, then add dates=dmy or dates=mdy.")
        order = "dmy" if day_first else "mdy"
    result, guessed = [], []
    for part in parts:
        if part and part[3] is None and order == "dmy":
            part = (part[0], part[2], part[1], "mdy")
        try:
            if not part:
                result.append(None)
            elif part[0]:
                result.append(date(*part[:3]))
            else:  # "12/28" is the most recent 28 December.
                this = date(today.year, *part[1:3])
                result.append(this if this <= today else date(today.year - 1, *part[1:3]))
                if not guessed or guessed[-1] != result[-1]:
                    guessed.append(result[-1])
        except ValueError:
            result.append(None)
    if len(set(guessed)) > 300 and len(guessed) > len(set(guessed)):
        raise Oops("The dates have no year and seem to cover more than one. Ask them to add the year.")
    return result, bool(guessed)


def _kind(title, series):
    """Whether days are added up, averaged, or only the newest counts."""
    values = [series[d] for d in sorted(series)]
    steps = [b - a for a, b in zip(values, values[1:])]

    def small(part):
        return bool(steps) and median_high(map(abs, steps)) <= part * abs(median_high(values))

    if _LEVEL.search(title):
        return "level"
    if _NOT_ADDED.search(title):
        return "avg"
    if _CROWD.search(title) and not _FRESH.search(title):
        same_way = max(sum(s >= 0 for s in steps), sum(s <= 0 for s in steps)) if steps else 0
        return "level" if small(0.01) or small(0.1) and same_way >= 0.75 * len(steps) else "sum"
    # Real daily amounts do not climb every single day for a week. A running total does.
    climbs = not _FRESH.search(title) and len(values) >= 8 and min(steps) >= 0 and sum(s > 0 for s in steps) >= 0.5 * len(steps) and small(0.05)
    return "level" if climbs else "sum"


def _header(rows):
    """Titles and notes often sit above the real header."""
    return next((i for i, row in enumerate(rows[:15]) if sum(bool(c) for c in row) >= 2
                 and any(_parts(c) for r in rows[i + 1:i + 6] for c in r) and not any(_parts(c) for c in row)), None)


def _usable(rows, head, when, wanted, days):
    """Decide which rows count: merged date cells, a second table underneath, failed payments, total rows."""
    notes = []
    days, kept, block = list(days), set(), set()
    counted = [any(_amount(row[i]) is not None for i in wanted) for row in rows]
    total = [not row[when] and any(_TOTAL.search(c) for c in row) for row in rows]
    blank = [n for n, row in enumerate(rows) if counted[n] and not row[when] and not total[n]]
    status = next((i for i, title in enumerate(head) if _STATUS.search(title)), None)
    if len(blank) >= 0.2 * sum(counted):  # The date is only written once for several rows.
        for n in blank:
            days[n] = days[n - 1] if n else None
    elif blank:
        notes.append(f"{len(blank)} rows with numbers have no date and were left out.")
    failed, nothing, again = 0, set(), 0
    skipping = False
    for n, row in enumerate(rows):
        if row[when] and row[when].lower() == head[when].lower():  # The header again: a new page or another table?
            later = set()
            for m in range(n + 1, len(rows)):
                if rows[m][when].lower() == head[when].lower():
                    break
                later.add(days[m])
            kept |= block
            block, skipping = set(), bool((later - {None}) & kept)
            again += skipping
        if skipping:
            days[n] = None
        elif status is not None and days[n] and _FAILED.search(row[status]):
            nothing.add(days[n].isoformat())
            days[n] = None
            failed += 1
        elif days[n]:
            block.add(days[n])
    if again:
        notes.append("There is more than one table in this file. Only the first was read.")
    if failed:
        notes.append(f"{failed} rows marked as failed or cancelled were left out.")
    return days, nothing, notes


def _sheet_rows(where):
    rows = [[c.strip() for c in row] for row in table(where) if any(c.strip() for c in row)]
    top = _header(rows)
    if top is None and any(sum(_parts(c) is not None for c in row) >= 3 for row in rows[:15]):  # Dates across the top.
        rows = [list(row) for row in zip_longest(*rows, fillvalue="")]
        rows[0][0] = rows[0][0] or "Date"
        top = _header(rows)
    if top is None:
        raise Oops("No table with a date column was found. It needs a header row, one column of dates "
                   "and at least one column of numbers.")
    head = [c or f"column {i + 1}" for i, c in enumerate(rows[top])]
    if top and sum(map(bool, rows[top - 1])) == 1 and sum(map(bool, rows[top])) == 2:  # "Reach" above "Date, Primary"
        head = [next(filter(None, rows[top - 1])) if c.lower() in ("primary", "value", "數值", "数值") else c for c in head]
    body = [row + [""] * (len(head) - len(row)) for row in rows[top + 1:]]

    swapped = []
    for i, title in enumerate(head):
        dots, certain = _dots([row[i] for row in body if row[i] and _parts(row[i]) is None], title)
        if dots:
            for row in body:
                row[i] = re.sub(r"(?<=\d)\.(?=\d{3}(?!\d))", "", row[i])
            if not certain:
                swapped.append(title)
    return head, body, swapped


def _columns(params, head, body, notes):
    def column(name):
        for index, title in enumerate(head):
            if title.lower() == name.strip().lower():
                return index
        raise Oops(f'There is no column "{name}". There is: ' + ", ".join(head))

    def share(index, test):
        filled = [row[index] for row in body if row[index]]
        return sum(test(c) for c in filled) / len(filled) if filled else 0

    dated = [i for i in range(len(head)) if share(i, lambda c: _parts(c) is not None) > 0.6]
    if params.get("date"):
        when = column(params["date"])
    elif dated:
        when = max(dated, key=lambda i: bool(_DATE_HEAD.search(head[i])))
        if _ITEMS.search(head[when]):
            raise Oops(f'"{head[when]}" is the day each thing came out, so this is a list of things, not numbers by day. '
                       f"Ask for an export by day. If they do want it like this, add date={head[when]}.")
    else:
        raise Oops("No column holds dates. There is: " + ", ".join(head))
    if params.get("columns"):
        wanted = [column(name) for name in params["columns"].split(",")]
    else:
        wanted = [i for i in range(len(head)) if i != when and i not in dated and not _NAMES.search(head[i]) and share(i, lambda c: _amount(c) is not None) > 0.6]
    if not wanted:
        raise Oops("No column of numbers was found. There is: " + ", ".join(head))
    for i, title in enumerate(head):
        if not params.get("columns") and i != when and i not in dated and i not in wanted and not _NAMES.search(title) \
                and share(i, lambda c: bool(_LOOKS.match(c))) > 0.6:
            notes.append(f"Column {title} was left out, because its values could not be read as numbers.")
    label = column(params["by"]) if params.get("by") else None
    return when, wanted, label


def _field(title, buckets, unit, items):
    kind = "avg" if unit == "%" else _kind(title, {d: v[-1] for d, v in buckets.items()})
    if kind == "avg" and items and _PRICE.search(title) and not re.search("unit|each", title, re.IGNORECASE):
        kind = "sum"
    field = {"label": title, "kind": kind, "good": "down" if _LESS.search(title) else "up" if _MORE.search(title) else "none"}
    if kind == "sum" and (items or _LESS.search(title)):
        field["sparse"] = True  # A day without a purchase cost nothing.
    if inside := _UNIT.match(title):  # "Weight (kg)"
        code = _CODES.get(inside[2].lower())
        field.update(label=inside[1], unit="currency:" + code if code else inside[2])
    elif unit:
        field["unit"] = unit
    return field


def read(params, today):
    fields, found, notes, groups = {}, {}, [], {}
    head, body, swapped = _sheet_rows(params["file"])
    when, wanted, label = _columns(params, head, body, notes)
    days, guessed = _dates([row[when] for row in body], params.get("dates"), today)
    skipped = sum(1 for d, row in zip(days, body) if d is None and row[when] and row[when].lower() != head[when].lower()
                  and any(_amount(row[i]) is not None for i in wanted) and not any(_TOTAL.search(c) for c in row))
    days, nothing, row_notes = _usable(body, head, when, wanted, days)
    notes.extend(row_notes)
    used = [d for d in days if d]
    items = len(used) >= 1.3 * len(set(used)) and any(_ITEM.search(title) for title in head)  # A list of purchases.
    future = sum(1 for d in days if d and d > today)
    for position, index in enumerate(wanted[:12]):
        title = head[index]
        key = f"c{position + 1}"
        buckets = {}
        for day, row in zip(days, body):
            amount = _amount(row[index]) if row[index] else None
            if day is None or amount is None or day > today:
                continue
            buckets.setdefault(day.isoformat(), []).append(amount)
            if label is not None and position == 0 and (today - day).days <= 28 and row[label]:
                groups[row[label]] = groups.get(row[label], 0) + amount
        cells = [row[index] for row in body if row[index]]
        lost = sum(1 for c in cells if _amount(c) is None and re.search(r"\d", c))
        if lost:
            notes.append(f"{lost} cells in {title} could not be read as numbers and were left out.")
        unit = _cell_unit([c for c in cells if _amount(c) is not None], " ".join(head))
        fields[key] = _field(title, buckets, unit, items)
        kind = fields[key]["kind"]
        everything = [a for v in buckets.values() for a in v]
        if _LESS.search(title) and everything and max(everything) <= 0:  # Refunds written as -12.50. More of them is not "down".
            buckets = {day: [-a for a in v] for day, v in buckets.items()}
        found[key] = {day: round(sum(v) if kind == "sum" else v[-1] if kind == "level" else sum(v) / len(v), 6)
                      for day, v in buckets.items()}
        if kind == "sum":  # A day with only failed payments earned nothing. It is not a missing day.
            found[key].update({day: 0 for day in nothing if day not in found[key] and day <= today.isoformat()})
    notes.extend(f"In {title}, the dot was read as a thousands mark: 1.150 is one thousand one hundred and fifty. Check one number with them."
                 for title in swapped)
    if guessed:
        notes.append("The dates have no year, so each one was taken as the most recent.")
    if skipped:
        notes.append(f"{skipped} rows were left out because their date could not be read.")
    if future:
        notes.append(f"{future} rows were left out because their date is in the future.")
    lists = [{"title": f"{head[wanted[0]]} · {head[label]}", "unit": "",
              "items": sorted(groups.items(), key=lambda p: -p[1])[:10]}] if groups else []
    return {"days": found, "fields": fields, "lists": lists, "unit": {}, "notes": notes}
