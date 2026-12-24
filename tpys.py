import urllib.request, ssl, re, html, hashlib, datetime
from xml.sax.saxutils import escape

URL = "https://tpys.teias.gov.tr/tpys/app/login.htm"
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
raw = urllib.request.urlopen(req, context=ctx, timeout=60).read().decode("utf-8", "ignore")

# HTML -> satır satır metin
t = re.sub(r"(?is)<(script|style).*?</\1>", "", raw)
t = re.sub(r"(?i)<br\s*/?>|</(p|div|li|tr|td|h\d|span|a)>", "\n", t)
t = html.unescape(re.sub(r"<[^>]+>", " ", t))
lines = [re.sub(r"\s+", " ", l).strip() for l in t.split("\n")]
lines = [l for l in lines if l]

# DUYURULAR bölümünden sonrasını al
start = next((i for i, l in enumerate(lines) if l.upper().startswith("DUYURULAR")), None)
block = lines[start + 1:] if start is not None else []
open("tpys_debug.txt", "w", encoding="utf-8").write("\n".join(block))

items = []
date_re = re.compile(r"^\d{2}\.\d{2}\.\d{4}$")
idx = [i for i, l in enumerate(block) if date_re.match(l)]
for n, i in enumerate(idx):
    title = block[i - 1] if i > 0 else "TPYS Duyurusu"
    end = idx[n + 1] - 1 if n + 1 < len(idx) else len(block)
    body = " ".join(block[i + 1:end])
    items.append((title, block[i], body))
if not items and block:  # yapı farklıysa tüm bölümü tek kayıt yap
    items.append(("TPYS Duyuruları", "", " ".join(block)[:3000]))

now = datetime.datetime.utcnow().strftime("%a, %d %b %Y %H:%M:%S GMT")
out = ['<?xml version="1.0" encoding="UTF-8"?>', '<rss version="2.0"><channel>',
       "<title>TEİAŞ TPYS Duyuruları</title>", f"<link>{URL}</link>",
       "<description>TPYS giriş sayfası duyuruları</description>",
       f"<lastBuildDate>{now}</lastBuildDate>"]
for title, date, body in items:
    gid = hashlib.md5((title + date + body).encode()).hexdigest()
    out.append(f"<item><title>{escape(date + ' - ' + title)}</title><link>{URL}</link>"
               f"<guid isPermaLink=\"false\">{gid}</guid>"
               f"<description>{escape(body)}</description></item>")
out.append("</channel></rss>")
open("tpys.xml", "w", encoding="utf-8").write("\n".join(out))
print(len(items), "duyuru yazildi")
