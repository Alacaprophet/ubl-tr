"""Faturayı HTML'e çevirme.

Önce faturanın içine gömülü XSLT şablonu denenir; bu, entegratörün ya da
GİB portalının gösterdiği görüntüyle aynı sonucu verir ama lxml gerektirir
(pip install "ubl-tr[html]"). Şablon yoksa ya da lxml kurulu değilse,
bağımlılıksız basit bir görünüm üretilir.
"""

from html import escape

from .okuyucu import oku


def _xslt_ile(xml_bytes, xslt_bytes):
    try:
        from lxml import etree
    except ImportError:
        return None
    # Faturalarla gelen şablonlar dışarıdan dosya ya da ağ kaynağı çekmesin
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    access = etree.XSLTAccessControl.DENY_ALL
    transform = etree.XSLT(etree.fromstring(xslt_bytes, parser), access_control=access)
    return str(transform(etree.fromstring(xml_bytes, parser)))


def _para(d, birim):
    if d is None:
        return ""
    # 1234567.8 -> 1.234.567,80
    s = "{:,.2f}".format(d).replace(",", "X").replace(".", ",").replace("X", ".")
    return "%s %s" % (s, birim or "")


def basit_html(f):
    """XSLT olmadan, faturanın temel bilgilerini gösteren sade bir HTML."""
    e = lambda x: escape(str(x)) if x is not None else ""  # noqa: E731
    pb = f.para_birimi
    satirlar = "".join(
        "<tr><td>%s</td><td>%s</td><td class=r>%s %s</td><td class=r>%s</td><td class=r>%s</td></tr>"
        % (e(s.sira), e(s.ad), e(s.miktar), e(s.birim), e(_para(s.birim_fiyat, pb)), e(_para(s.tutar, pb)))
        for s in f.satirlar)
    vergiler = "".join(
        "<tr><th>%s %%%s</th><td class=r>%s</td></tr>" % (e(v.ad or v.kod), e(v.oran), e(_para(v.tutar, pb)))
        for v in f.vergiler)
    tevkifat = "".join(
        "<tr><th>Tevkifat %s</th><td class=r>-%s</td></tr>" % (e(v.ad or v.kod), e(_para(v.tutar, pb)))
        for v in f.tevkifatlar)

    def taraf(t, baslik):
        return ("<div class=taraf><h3>%s</h3><b>%s</b><br>%s: %s<br>Vergi dairesi: %s<br>%s</div>"
                % (baslik, e(t.unvan), e(t.kimlik_turu or "VKN/TCKN"), e(t.vkn_tckn), e(t.vergi_dairesi), e(t.adres)))

    return """<!DOCTYPE html>
<html lang="tr"><head><meta charset="utf-8"><title>%(no)s</title>
<style>
body{font:14px/1.4 system-ui,sans-serif;max-width:900px;margin:2em auto;color:#222}
table{border-collapse:collapse;width:100%%}td,th{border-bottom:1px solid #ddd;padding:6px;text-align:left}
.r{text-align:right}.taraflar{display:flex;gap:2em}.taraf{flex:1}.toplam{width:50%%;margin-left:auto}
.not{color:#666;font-size:12px}
</style></head><body>
<h1>%(profil)s</h1>
<p>Fatura no: <b>%(no)s</b> &middot; Tarih: %(tarih)s &middot; Tip: %(tip)s<br>ETTN: %(ettn)s</p>
<div class=taraflar>%(satici)s%(alici)s</div>
<h3>Mal / hizmet</h3>
<table><tr><th>#</th><th>Açıklama</th><th class=r>Miktar</th><th class=r>Birim fiyat</th><th class=r>Tutar</th></tr>%(satirlar)s</table>
<table class=toplam>
<tr><th>Mal/hizmet toplamı</th><td class=r>%(mh)s</td></tr>%(vergiler)s%(tevkifat)s
<tr><th>Vergiler dahil toplam</th><td class=r>%(dahil)s</td></tr>
<tr><th>Ödenecek tutar</th><td class=r><b>%(odenecek)s</b></td></tr>
</table>
%(notlar)s
<p class=not>Bu görünüm ubl-tr tarafından üretildi; resmi fatura görüntüsü değildir.</p>
</body></html>""" % {
        "no": e(f.fatura_no), "profil": e(f.profil or "Fatura"), "tarih": e(f.tarih), "tip": e(f.tip),
        "ettn": e(f.ettn), "satici": taraf(f.satici, "Satıcı"), "alici": taraf(f.alici, "Alıcı"),
        "satirlar": satirlar, "vergiler": vergiler, "tevkifat": tevkifat,
        "mh": e(_para(f.mal_hizmet_toplam, pb)), "dahil": e(_para(f.vergi_dahil_tutar, pb)),
        "odenecek": e(_para(f.odenecek_tutar, pb)),
        "notlar": "".join("<p class=not>%s</p>" % e(n) for n in f.notlar),
    }


def html(xml, sablon=True):
    """Fatura XML'ini HTML string'e çevirir.

    sablon=True: gömülü XSLT varsa ve lxml kuruluysa onu kullanır.
    """
    if hasattr(xml, "__fspath__"):
        with open(xml, "rb") as fh:
            xml = fh.read()
    if isinstance(xml, str):
        xml = xml.encode("utf-8")
    f = oku(xml)
    if sablon and f.xslt:
        sonuc = _xslt_ile(xml, f.xslt)
        if sonuc:
            return sonuc
    return basit_html(f)
