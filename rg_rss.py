#!/usr/bin/env python3
"""Resmî Gazete günlük fihristinden RSS üretir (yalnızca Python standart kütüphanesi).
Çıktılar: docs/resmigazete.xml (tüm mevzuat başlıkları), docs/resmigazete-enerji.xml (enerji filtresi)."""
import html, re, sys, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin
from xml.sax.saxutils import escape

TR = timezone(timedelta(hours=3))
GUN = 7  # geriye kaç gün taranacak
BASE = "https://www.resmigazete.gov.tr/eskiler/{y}/{m}/{d}{suf}.htm"
ENERJI = ["elektrik", "enerji", "epdk", "teiaş", "epiaş", "iletim", "dağıtım", "yenilenebilir",
          "lisanssız", "yan hizmet", "dengeleme", "uzlaştırma", "tarife", "kapasite mekanizması"]
HARIC = ["petrol", "akaryakıt", "lpg", "doğal gaz", "doğalgaz", "sıvılaştırılmış"]
BOLUM_ATLA = ["ilân", "ilan"]  # ilan bölümü linkleri RSS'e alınmaz

def low(s):
    return s.replace("I", "ı").replace("İ", "i").lower()

def indir(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml", "Accept-Language": "tr-TR,tr;q=0.9"})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read(); ct = r.headers.get("Content-Type", "")
    m = re.search(r"charset=([\w-]+)", ct) or re.search(rb'charset=["\']?([\w-]+)', raw[:3000])
    enc = (m.group(1).decode() if isinstance(m.group(1), bytes) else m.group(1)) if m else "utf-8"
    try:
        return raw.decode(enc, errors="replace")
    except LookupError:
        return raw.decode("utf-8", errors="replace")

class Fihrist(HTMLParser):
    """Bağlantıları ve önlerindeki bölüm başlıklarını toplar."""
    def __init__(self):
        super().__init__(); self.items = []; self.href = None; self.buf = []; self.bolum = ""; self.txt = []
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.href = dict(attrs).get("href"); self.buf = []
    def handle_endtag(self, tag):
        if tag == "a" and self.href is not None:
            t = re.sub(r"\s+", " ", "".join(self.buf)).strip(" –-\u2013\u2014")
            self.items.append((self.bolum, t, self.href)); self.href = None
    def handle_data(self, data):
        if self.href is not None:
            self.buf.append(data)
        else:
            t = re.sub(r"\s+", " ", data).strip()
            if len(t) > 3 and t.upper() == t and any(c.isalpha() for c in t):
                self.bolum = t  # BÜYÜK HARFLİ bölüm başlığı (YÖNETMELİKLER, TEBLİĞ ...)

def sayfa_kayitlari(url, gun):
    p = Fihrist(); p.feed(indir(url)); out = []
    for bolum, baslik, href in p.items:
        if not href or len(baslik) < 15 or href.startswith(("javascript", "mailto", "#")):
            continue
        if any(k in low(bolum) for k in BOLUM_ATLA) or low(baslik).startswith(("a -", "b -", "c -", "ç -")):
            continue
        link = urljoin(url, href)
        if "resmigazete.gov.tr" not in link:
            continue
        out.append({"baslik": baslik, "bolum": bolum, "link": link, "tarih": gun})
    return out

def topla(bugun):
    kayit, gorulen, durum = [], set(), []
    for i in range(GUN):
        g = bugun - timedelta(days=i)
        for suf in ["", "M1", "M2", "M3"]:
            url = BASE.format(y=g.strftime("%Y"), m=g.strftime("%m"), d=g.strftime("%Y%m%d"), suf=suf)
            try:
                rs = sayfa_kayitlari(url, g)
                durum.append(f"OK  {url} ({len(rs)} kayıt)")
            except urllib.error.HTTPError as e:
                if suf == "": durum.append(f"HATA {url} HTTP {e.code}")
                continue
            except Exception as e:  # ağ hatası vb.
                if suf == "": durum.append(f"HATA {url} {e}")
                continue
            for r in rs:
                if r["link"] not in gorulen:
                    gorulen.add(r["link"]); kayit.append(r)
    return kayit, durum

def enerji_mi(b):
    l = low(b)
    if any(h in l for h in HARIC) and "elektrik" not in l:
        return False
    return any(k in l for k in ENERJI)

def rss(baslik, kayitlar, simdi):
    items = []
    for r in kayitlar:
        dt = datetime(r["tarih"].year, r["tarih"].month, r["tarih"].day, 0, 5, tzinfo=TR)
        items.append(f"""  <item>
    <title>{escape(r['baslik'])}</title>
    <link>{escape(r['link'])}</link>
    <guid isPermaLink="true">{escape(r['link'])}</guid>
    <category>{escape(r['bolum'])}</category>
    <description>{escape(r['bolum'] + ' | Resmî Gazete ' + r['tarih'].strftime('%d.%m.%Y'))}</description>
    <pubDate>{format_datetime(dt)}</pubDate>
  </item>""")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
<channel>
  <title>{escape(baslik)}</title>
  <link>https://www.resmigazete.gov.tr/</link>
  <description>Resmî Gazete fihristinden otomatik üretilmiştir. Resmî kaynak değildir; metinler resmigazete.gov.tr'den teyit edilmelidir.</description>
  <language>tr</language>
  <lastBuildDate>{format_datetime(simdi)}</lastBuildDate>
{chr(10).join(items)}
</channel>
</rss>
"""

def main():
    simdi = datetime.now(TR)
    kayit, durum = topla(simdi.date())
    print("\n".join(durum))
    if not any(d.startswith("OK") for d in durum):
        print("Hiçbir sayfa alınamadı; mevcut RSS dosyaları korunuyor.")
        sys.exit(1)
    kayit.sort(key=lambda r: r["tarih"], reverse=True)
    Path("docs").mkdir(exist_ok=True)
    Path("docs/resmigazete.xml").write_text(rss("Resmî Gazete - Mevzuat Başlıkları", kayit, simdi), encoding="utf-8")
    enerji = [r for r in kayit if enerji_mi(r["baslik"])]
    Path("docs/resmigazete-enerji.xml").write_text(rss("Resmî Gazete - Enerji / Elektrik", enerji, simdi), encoding="utf-8")
    print(f"Toplam {len(kayit)} kayıt, enerji {len(enerji)} kayıt yazıldı.")

if __name__ == "__main__":
    main()
