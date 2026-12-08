"""Things made for Kazakhstan – Akezhan (database and orders).

  - bin_is_valid(): the BIN / IIN of a company or a person: 12 digits, the last one is a check digit;
  - amount_in_words(): "Пятьдесят шесть тысяч девятьсот тенге 00 тиын" – the sum in words, as on real invoices in Kazakhstan;
  - order_message() / call_message() / debt_message() / supplier_message(): ready WhatsApp texts in Russian and Kazakh;
  - qr_svg() / qr_png(): a QR code made with the Python standard library only (no new library to install).
"""
import struct
import zlib
from urllib.parse import quote

# ---------- BIN / IIN ----------

WEIGHTS_1 = range(1, 12)                             # 1, 2, ..., 11
WEIGHTS_2 = [3, 4, 5, 6, 7, 8, 9, 10, 11, 1, 2]      # used when the first sum gives 10


def bin_is_valid(value):
    """BIN (company) or IIN (person): 12 digits. Check digit = sum(digit * weight) mod 11 with the weights 1..11;
    if that is 10, the second weights are used; if it is 10 again, the number is not valid."""
    if not value or len(value) != 12 or not value.isdigit():
        return False
    digits = [int(d) for d in value]
    check = sum(d * w for d, w in zip(digits, WEIGHTS_1)) % 11
    if check == 10:
        check = sum(d * w for d, w in zip(digits, WEIGHTS_2)) % 11
        if check == 10:
            return False
    return check == digits[11]


def bin_check_sql(postgres=False, indent="        "):
    """The same rule as a CHECK of the database (SQLite and PostgreSQL), so the database has the last word.
    CASE <sum with weights 1..11> % 11: 10 -> use the second weights; equal to the last digit -> TRUE.
    (A second sum of 10 never equals a digit, so that number is rejected too.)"""
    def total(weights):
        return " + ".join(f"{w}*CAST(substr(bin, {i}, 1) AS INTEGER)" for i, w in enumerate(weights, start=1))
    last = "CAST(substr(bin, 12, 1) AS INTEGER)"
    digits = "bin ~ '^[0-9]{12}$'" if postgres else "length(bin) = 12 AND bin NOT GLOB '*[^0-9]*'"
    return (f"bin IS NULL OR CASE WHEN {digits} THEN\n"
            f"{indent}CASE ({total(WEIGHTS_1)}) % 11\n"
            f"{indent}WHEN 10 THEN ({total(WEIGHTS_2)}) % 11 = {last}\n"
            f"{indent}WHEN {last} THEN TRUE ELSE FALSE END\n"
            f"{indent}ELSE FALSE END")


# ---------- the sum in words ----------

RU_UNITS = ["", "один", "два", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]
RU_UNITS_F = ["", "одна", "две"] + RU_UNITS[3:]      # "одна тысяча", "две тысячи"
RU_TEENS = ["десять", "одиннадцать", "двенадцать", "тринадцать", "четырнадцать", "пятнадцать", "шестнадцать",
            "семнадцать", "восемнадцать", "девятнадцать"]
RU_TENS = ["", "", "двадцать", "тридцать", "сорок", "пятьдесят", "шестьдесят", "семьдесят", "восемьдесят", "девяносто"]
RU_HUNDREDS = ["", "сто", "двести", "триста", "четыреста", "пятьсот", "шестьсот", "семьсот", "восемьсот", "девятьсот"]
RU_SCALES = [(("тысяча", "тысячи", "тысяч"), True), (("миллион", "миллиона", "миллионов"), False),
             (("миллиард", "миллиарда", "миллиардов"), False)]

KK_UNITS = ["", "бір", "екі", "үш", "төрт", "бес", "алты", "жеті", "сегіз", "тоғыз"]
KK_TENS = ["", "он", "жиырма", "отыз", "қырық", "елу", "алпыс", "жетпіс", "сексен", "тоқсан"]
KK_SCALES = ["мың", "миллион", "миллиард"]


def _ru_group(n, female=False):
    units = RU_UNITS_F if female else RU_UNITS
    words = [RU_HUNDREDS[n // 100]]
    rest = n % 100
    words += [RU_TEENS[rest - 10]] if 10 <= rest < 20 else [RU_TENS[rest // 10], units[rest % 10]]
    return [w for w in words if w]


def _ru_form(n, forms):
    if 11 <= n % 100 <= 14:
        return forms[2]
    return forms[0] if n % 10 == 1 else forms[1] if 2 <= n % 10 <= 4 else forms[2]


def _kk_group(n):
    words = []
    if n // 100:
        words += ([KK_UNITS[n // 100]] if n // 100 > 1 else []) + ["жүз"]
    return words + [w for w in (KK_TENS[n % 100 // 10], KK_UNITS[n % 10]) if w]


def _groups(n):
    """123456789 -> [789, 456, 123]: groups of three digits, the smallest first."""
    groups = []
    while n:
        groups.append(n % 1000)
        n //= 1000
    return groups


def amount_in_words(amount, lang="ru"):
    """56900 -> 'Пятьдесят шесть тысяч девятьсот тенге 00 тиын' (ru) / 'Елу алты мың тоғыз жүз теңге 00 тиын' (kk)."""
    tenge = int(round(float(amount) * 100))
    whole, tiyn = divmod(tenge, 100)
    words = []
    for scale, group in reversed(list(enumerate(_groups(whole)))):
        if not group:
            continue
        if lang == "kk":
            words += _kk_group(group) + ([KK_SCALES[scale - 1]] if scale else [])
        else:
            forms, female = RU_SCALES[scale - 1] if scale else (None, False)
            words += _ru_group(group, female) + ([_ru_form(group, forms)] if scale else [])
    if not words:
        words = ["нөл" if lang == "kk" else "ноль"]
    text = " ".join(words) + (f" теңге {tiyn:02d} тиын" if lang == "kk" else f" тенге {tiyn:02d} тиын")
    return text[0].upper() + text[1:]


# ---------- WhatsApp texts ----------

def money(value):
    return f"{float(value):,.0f} ₸".replace(",", " ")


ORDER_TEXTS = {
    "ru": {
        "New": "Здравствуйте, {name}! Ваш заказ №{order} на сумму {total} принят. Доставка: {delivery}. Спасибо!",
        "Paid": "Здравствуйте, {name}! Оплата по заказу №{order} ({total}) получена. Доставка: {delivery}.",
        "Delivered": "Здравствуйте, {name}! Ваш заказ №{order} доставлен. Спасибо, что выбираете нас!",
        "Cancelled": "Здравствуйте, {name}! Ваш заказ №{order} отменён. Если это ошибка, напишите нам.",
    },
    "kk": {
        "New": "Сәлеметсіз бе, {name}! Сіздің №{order} тапсырысыңыз ({total}) қабылданды. Жеткізу: {delivery}. Рахмет!",
        "Paid": "Сәлеметсіз бе, {name}! №{order} тапсырыс бойынша төлем ({total}) алынды. Жеткізу: {delivery}.",
        "Delivered": "Сәлеметсіз бе, {name}! Сіздің №{order} тапсырысыңыз жеткізілді. Бізді таңдағаныңызға рахмет!",
        "Cancelled": "Сәлеметсіз бе, {name}! Сіздің №{order} тапсырысыңыз жойылды. Егер бұл қате болса, бізге жазыңыз.",
    },
}
CALL_TEXTS = {
    "ru": "Здравствуйте, {name}! Давно не было заказов. Пополнить запас? Можем доставить на этой неделе.",
    "kk": "Сәлеметсіз бе, {name}! Біраз уақыт тапсырыс болмады. Қорды толтырайық па? Осы аптада жеткізе аламыз.",
}


DEBT_TEXTS = {
    "ru": "Здравствуйте, {name}! Напоминаем об оплате за доставленный товар: осталось {owed} (заказы {orders}). "
          "Оплатить можно через Kaspi или наличными. Спасибо!",
    "kk": "Сәлеметсіз бе, {name}! Жеткізілген тауардың төлемі туралы еске саламыз: {owed} қалды (тапсырыстар {orders}). "
          "Kaspi арқылы немесе қолма-қол төлеуге болады. Рахмет!",
}


def signed(text, business):
    return f"{text} — {business}" if business else text


def order_message(lang, status, name, order_id, total, delivery, business=""):
    text = ORDER_TEXTS[lang][status].format(name=name, order=order_id, total=money(total), delivery=delivery)
    return signed(text, business)


def call_message(lang, name, business=""):
    return signed(CALL_TEXTS[lang].format(name=name), business)


def debt_message(lang, name, owed, order_ids, business=""):
    """A polite payment reminder for the Client debts page: how much is left and for which orders."""
    orders = ", ".join(f"№{oid}" for oid in order_ids)
    return signed(DEBT_TEXTS[lang].format(name=name, owed=money(owed), orders=orders), business)


SUPPLIER_TEXTS = {
    "ru": ("Здравствуйте, {name}! Это {business}. Хотим заказать:\n{lines}\n"
           "Подскажите, пожалуйста, сумму и дату доставки. Спасибо!", "шт."),
    "kk": ("Сәлеметсіз бе, {name}! Бұл {business}. Тапсырыс бергіміз келеді:\n{lines}\n"
           "Сомасы мен жеткізу күнін айтып жібересіз бе? Рахмет!", "дана"),
}


def supplier_message(lang, name, business, items):
    """An order to a supplier ("What to buy" page): items = [(product name, quantity), ...], one line each."""
    text, unit = SUPPLIER_TEXTS[lang]
    lines = "\n".join(f"{k}) {product} — {qty} {unit}" for k, (product, qty) in enumerate(items, start=1))
    return text.format(name=name, business=business, lines=lines)


def kaspi_demo_text(seller, order_id, total):
    """What the demo QR says when scanned (order page and Word invoice). NOT a real Kaspi payment:
    a real Kaspi QR is given to a shop by Kaspi Pay after it connects."""
    return f"DEMO Kaspi QR | {seller} | Invoice No {order_id} | {money(total)}"


def wa_link(phone, text):
    """https://wa.me/77010000001?text=... – opens WhatsApp with the text ready to send (wa.me needs no +)."""
    return f"https://wa.me/{(phone or '').replace('+', '')}?text={quote(text)}"


# ---------- QR code (ISO/IEC 18004: byte mode, error correction level M, versions 1–10) ----------

ECC_PER_BLOCK = [0, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26]   # level M, by version
BLOCKS = [0, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5]
FORMAT_M = 0                                         # the 2 format bits of level M


def _raw_modules(ver):
    result = (16 * ver + 128) * ver + 64
    if ver >= 2:
        align = ver // 7 + 2
        result -= (25 * align - 10) * align - 55
        if ver >= 7:
            result -= 36
    return result


def _data_codewords(ver):
    return _raw_modules(ver) // 8 - ECC_PER_BLOCK[ver] * BLOCKS[ver]


def _gf_mul(x, y):
    z = 0
    for i in reversed(range(8)):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z


def _rs_divisor(degree):
    result = [0] * (degree - 1) + [1]
    root = 1
    for _ in range(degree):
        for j in range(degree):
            result[j] = _gf_mul(result[j], root)
            if j + 1 < degree:
                result[j] ^= result[j + 1]
        root = _gf_mul(root, 0x02)
    return result


def _rs_remainder(data, divisor):
    result = [0] * len(divisor)
    for byte in data:
        factor = byte ^ result.pop(0)
        result.append(0)
        for i, coef in enumerate(divisor):
            result[i] ^= _gf_mul(coef, factor)
    return result


def _codewords(text):
    data = text.encode("utf-8")
    for ver in range(1, 11):
        count_bits = 8 if ver < 10 else 16
        capacity = _data_codewords(ver) * 8
        if 4 + count_bits + 8 * len(data) <= capacity:
            break
    else:
        raise ValueError("text too long for a QR code of version 10")
    bits = [0, 1, 0, 0] + [(len(data) >> i) & 1 for i in reversed(range(count_bits))]
    for byte in data:
        bits += [(byte >> i) & 1 for i in reversed(range(8))]
    bits += [0] * min(4, capacity - len(bits))
    bits += [0] * (-len(bits) % 8)
    words = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = 0xEC
    while len(words) < capacity // 8:
        words.append(pad)
        pad ^= 0xEC ^ 0x11
    # split into blocks, add the Reed-Solomon error correction, interleave
    blocks_n, ecc_len = BLOCKS[ver], ECC_PER_BLOCK[ver]
    raw = _raw_modules(ver) // 8
    short_n, short_len = blocks_n - raw % blocks_n, raw // blocks_n
    divisor, blocks, k = _rs_divisor(ecc_len), [], 0
    for i in range(blocks_n):
        block = words[k:k + short_len - ecc_len + (0 if i < short_n else 1)]
        k += len(block)
        ecc = _rs_remainder(block, divisor)
        if i < short_n:
            block = block + [0]
        blocks.append(block + ecc)
    result = []
    for i in range(len(blocks[0])):
        for j, block in enumerate(blocks):
            if i != short_len - ecc_len or j >= short_n:
                result.append(block[i])
    return ver, result


MASKS = [lambda x, y: (x + y) % 2 == 0, lambda x, y: y % 2 == 0, lambda x, y: x % 3 == 0,
         lambda x, y: (x + y) % 3 == 0, lambda x, y: (x // 3 + y // 2) % 2 == 0,
         lambda x, y: x * y % 2 + x * y % 3 == 0, lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
         lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0]


def qr_matrix(text):
    """The QR code as a list of rows of True (dark) / False (light), without the white border."""
    ver, data = _codewords(text)
    size = ver * 4 + 17
    dark = [[False] * size for _ in range(size)]
    fixed = [[False] * size for _ in range(size)]

    def put(x, y, value):
        dark[y][x], fixed[y][x] = value, True

    for i in range(size):                            # timing patterns
        put(6, i, i % 2 == 0)
        put(i, 6, i % 2 == 0)
    for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):     # the 3 finder squares (+ white separator)
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                if 0 <= cx + dx < size and 0 <= cy + dy < size:
                    put(cx + dx, cy + dy, max(abs(dx), abs(dy)) not in (2, 4))
    if ver > 1:                                      # alignment patterns
        count = ver // 7 + 2
        step = (ver * 8 + count * 3 + 5) // (count * 4 - 4) * 2
        spots = [6] + sorted(size - 7 - i * step for i in range(count - 1))
        for y in spots:
            for x in spots:
                if (x, y) in ((6, 6), (6, size - 7), (size - 7, 6)):
                    continue
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        put(x + dx, y + dy, max(abs(dx), abs(dy)) != 1)

    def format_bits(mask):
        data_bits = FORMAT_M << 3 | mask
        rem = data_bits
        for _ in range(10):
            rem = (rem << 1) ^ ((rem >> 9) * 0x537)
        bits = (data_bits << 10 | rem) ^ 0x5412
        bit = lambda i: (bits >> i) & 1 == 1
        for i in range(6):
            put(8, i, bit(i))
        put(8, 7, bit(6))
        put(8, 8, bit(7))
        put(7, 8, bit(8))
        for i in range(9, 15):
            put(14 - i, 8, bit(i))
        for i in range(8):
            put(size - 1 - i, 8, bit(i))
        for i in range(8, 15):
            put(8, size - 15 + i, bit(i))
        put(8, size - 8, True)                       # the dark module

    format_bits(0)                                   # reserve the places
    if ver >= 7:                                     # version information
        rem = ver
        for _ in range(12):
            rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
        bits = ver << 12 | rem
        for i in range(18):
            value = (bits >> i) & 1 == 1
            a, b = size - 11 + i % 3, i // 3
            put(a, b, value)
            put(b, a, value)

    i, right = 0, size - 1                           # the data: in zig-zag columns of 2, from the bottom right
    while right >= 1:
        if right == 6:
            right = 5
        for vert in range(size):
            for j in range(2):
                x = right - j
                y = size - 1 - vert if (right + 1) & 2 == 0 else vert
                if not fixed[y][x] and i < len(data) * 8:
                    dark[y][x] = (data[i >> 3] >> (7 - (i & 7))) & 1 == 1
                    i += 1
        right -= 2

    best = None
    for mask, rule in enumerate(MASKS):              # try the 8 masks, keep the one easiest to scan
        trial = [[dark[y][x] ^ (not fixed[y][x] and rule(x, y)) for x in range(size)] for y in range(size)]
        score = _penalty(trial)
        if best is None or score < best[0]:
            best = (score, mask, trial)
    _, mask, dark = best
    fixed = [[False] * size for _ in range(size)]
    format_bits(mask)
    return dark


def _penalty(m):
    """A simple score of the standard: long runs of one colour, 2x2 blocks, too much dark or light."""
    size, score = len(m), 0
    for line in m + [list(col) for col in zip(*m)]:
        run = 1
        for a, b in zip(line, line[1:]):
            if a == b:
                run += 1
            else:
                score += run - 2 if run >= 5 else 0
                run = 1
        score += run - 2 if run >= 5 else 0
    for y in range(size - 1):
        for x in range(size - 1):
            if m[y][x] == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1]:
                score += 3
    dark = sum(map(sum, m))
    score += abs(dark * 20 - size * size * 10) // (size * size) * 10
    return score


def qr_svg(text, module=4):
    m = qr_matrix(text)
    n = len(m) + 8                                   # 4 white modules around the code
    squares = "".join(f"M{x + 4},{y + 4}h1v1h-1z" for y, row in enumerate(m) for x, on in enumerate(row) if on)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" width="{n * module}" height="{n * module}" '
            f'shape-rendering="crispEdges" role="img" aria-label="QR code"><rect width="{n}" height="{n}" fill="#fff"/>'
            f'<path d="{squares}" fill="#000"/></svg>')


def qr_png(text, scale=8):
    """A black and white PNG (made with zlib from the standard library) – for the Word invoice."""
    m = qr_matrix(text)
    n = (len(m) + 8) * scale
    rows = []
    for y in range(n):
        my = y // scale - 4
        row = bytearray([0])                         # filter type 0 for every row
        for x in range(n):
            mx = x // scale - 4
            on = 0 <= my < len(m) and 0 <= mx < len(m) and m[my][mx]
            row.append(0 if on else 255)
        rows.append(bytes(row))

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))
