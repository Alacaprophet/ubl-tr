import json
import os
import pathlib
from decimal import Decimal

import pytest

from ubl_tr import FaturaOkunamadi, basit_html, html, kontrol_et, oku
from ubl_tr.__main__ import main

FIX = pathlib.Path(__file__).parent / "fixtures"


def kodlar(f):
    return {b.kod for b in kontrol_et(f)}


# --- okuma ------------------------------------------------------------------

def test_satis_faturasi():
    f = oku(FIX / "satis.xml")
    assert f.fatura_no == "ABC2026000000001"
    assert f.ettn == "f47ac10b-58cc-4372-a567-0e02b2c3d479"
    assert (f.profil, f.tip, f.ozellestirme) == ("TEMELFATURA", "SATIS", "TR1.2")
    assert (f.tarih, f.saat, f.para_birimi) == ("2026-12-18", "14:30:00", "TRY")
    assert f.notlar == ["Yalnız: Bin Dört Yüz On Altı Türk Lirası"]
    assert f.satir_sayisi == 2


def test_taraflar():
    f = oku(FIX / "satis.xml")
    assert f.satici.kimlik_turu == "VKN"
    assert f.satici.unvan == "Örnek Bilişim Ltd. Şti."
    assert f.satici.vergi_dairesi == "Kadıköy"
    assert f.satici.il == "İstanbul"
    assert f.satici.eposta == "fatura@example.com"
    assert f.alici.kimlik_turu == "TCKN"
    assert f.alici.vkn_tckn == "10000000146"
    assert f.alici.unvan == "Ayşe Yılmaz"          # şahıs: Person'dan
    assert f.alici.adres == "Örnek Sokak, 12, Çankaya, Ankara"


def test_satirlar_ve_toplamlar():
    f = oku(FIX / "satis.xml")
    s1, s2 = f.satirlar
    assert (s1.ad, s1.miktar, s1.birim, s1.birim_fiyat, s1.tutar) == (
        "Yazılım lisansı", Decimal("2"), "C62", Decimal("500.00"), Decimal("1000.00"))
    assert s2.iskonto == Decimal("20.00")
    assert s1.vergiler[0].oran == Decimal("20") and s1.vergiler[0].kod == "0015"
    assert f.mal_hizmet_toplam == Decimal("1180.00")
    assert f.toplam_vergi == Decimal("236.00")
    assert f.vergi_dahil_tutar == Decimal("1416.00")
    assert f.odenecek_tutar == Decimal("1416.00")


def test_tevkifat():
    f = oku(FIX / "tevkifat.xml")
    assert f.tip == "TEVKIFAT"
    assert f.toplam_tevkifat == Decimal("100.00")
    assert f.tevkifatlar[0].kod == "607"
    assert f.odenecek_tutar == Decimal("1100.00")


def test_gomulu_xslt():
    assert oku(FIX / "satis.xml").xslt.startswith(b"<?xml")
    assert oku(FIX / "tevkifat.xml").xslt is None


def test_bytes_ve_str_girdi():
    data = (FIX / "satis.xml").read_bytes()
    assert oku(data).fatura_no == oku(data.decode("utf-8")).fatura_no


@pytest.mark.parametrize("bozuk", [b"<a>", b"<Invoice/>", b"not xml at all"])
def test_okunamayan(bozuk):
    with pytest.raises(FaturaOkunamadi):
        oku(bozuk)


# --- kontroller -------------------------------------------------------------

def test_temiz_faturalarda_bulgu_yok():
    assert kontrol_et(oku(FIX / "satis.xml")) == []
    assert kontrol_et(oku(FIX / "tevkifat.xml")) == []


def test_bozuk_fatura():
    k = kodlar(oku(FIX / "bozuk.xml"))
    assert {"NO_BICIM", "ETTN_BICIM", "SATICI_VKN", "SATIR_SAYISI",
            "TOPLAM_SATIR", "SATIR_TUTAR", "TEVKIFAT_YOK"} <= k
    assert "ALICI_TCKN" not in k


def test_hata_ve_uyari_seviyeleri():
    bulgular = {b.kod: b.seviye for b in kontrol_et(oku(FIX / "bozuk.xml"))}
    assert bulgular["NO_BICIM"] == "hata"
    assert bulgular["SATIR_SAYISI"] == "uyari"


def test_fatura_no_yili_tarihle_uyusmali():
    f = oku(FIX / "satis.xml")
    f.tarih = "2027-01-02"
    assert "NO_YIL" in kodlar(f)


def test_toplam_vergi_dahil_tutmuyor():
    f = oku(FIX / "satis.xml")
    f.vergi_dahil_tutar = Decimal("1500.00")
    assert "TOPLAM_VERGI_DAHIL" in kodlar(f)


def test_yuvarlama_toleransi():
    f = oku(FIX / "satis.xml")
    f.vergi_dahil_tutar += Decimal("0.01")
    f.odenecek_tutar += Decimal("0.01")
    assert kontrol_et(f) == []


def test_bilinmeyen_profil_ve_tip():
    f = oku(FIX / "satis.xml")
    f.profil, f.tip = "UYDURMA", "BASKA"
    assert {"PROFIL", "TIP"} <= kodlar(f)


# --- HTML -------------------------------------------------------------------

def test_basit_html():
    out = basit_html(oku(FIX / "satis.xml"))
    assert "<title>ABC2026000000001</title>" in out
    assert "1.416,00 TRY" in out
    assert "Örnek Bilişim Ltd. Şti." in out
    assert "resmi fatura görüntüsü değildir" in out


def test_html_escape():
    f = oku(FIX / "satis.xml")
    f.satirlar[0].ad = "<script>alert(1)</script>"
    out = basit_html(f)
    assert "<script>" not in out and "&lt;script&gt;" in out


def test_html_sablonla():
    pytest.importorskip("lxml")
    out = html(FIX / "satis.xml")
    assert "ORNEK SABLON" in out and "ABC2026000000001" in out


def test_html_sablon_yoksa_basit_gorunum():
    assert "Mal / hizmet" in html(FIX / "tevkifat.xml")
    assert "Mal / hizmet" in html(FIX / "satis.xml", sablon=False)


def test_kotu_niyetli_sablon_dosya_okuyamaz(tmp_path):
    pytest.importorskip("lxml")
    import base64
    gizli = tmp_path / "gizli.txt"
    gizli.write_text("COK-GIZLI-ICERIK")
    kotu = ('<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform">'
            '<xsl:template match="/"><x><xsl:copy-of select="document(\'%s\')"/></x></xsl:template>'
            '</xsl:stylesheet>' % gizli.as_uri()).encode()
    xml = (FIX / "satis.xml").read_text(encoding="utf-8")
    eski = xml.split('mimeCode="application/xml">')[1].split("</cbc:EmbeddedDocumentBinaryObject>")[0]
    xml = xml.replace(eski, base64.b64encode(kotu).decode())

    try:
        out = html(xml.encode())
    except Exception:
        return   # lxml erişimi reddedip hata verdi: istediğimiz bu
    assert "COK-GIZLI-ICERIK" not in out


# --- komut satırı -----------------------------------------------------------

def test_cli_kontrol(capsys):
    assert main(["kontrol", str(FIX / "satis.xml"), str(FIX / "tevkifat.xml")]) == 0
    assert main(["kontrol", str(FIX / "bozuk.xml")]) == 1
    out = capsys.readouterr().out
    assert "sorun yok" in out and "HATA [NO_BICIM]" in out


def test_cli_ozet_json_xslt(capsys, tmp_path):
    assert main(["ozet", str(FIX / "satis.xml")]) == 0
    assert "ABC2026000000001" in capsys.readouterr().out

    assert main(["json", str(FIX / "satis.xml")]) == 0
    veri = json.loads(capsys.readouterr().out)
    assert veri["odenecek_tutar"] == "1416.00" and veri["xslt_var"] is True

    out = tmp_path / "s.xslt"
    assert main(["xslt", str(FIX / "satis.xml"), "-o", str(out)]) == 0
    assert out.read_bytes().startswith(b"<?xml")
    assert main(["xslt", str(FIX / "tevkifat.xml")]) == 1


def test_cli_html_dosyaya(tmp_path):
    out = tmp_path / "f.html"
    assert main(["html", str(FIX / "tevkifat.xml"), "-o", str(out)]) == 0
    assert "TVK2026000000042" in out.read_text(encoding="utf-8")


def test_cli_olmayan_dosya():
    assert main(["ozet", os.path.join(str(FIX), "yok.xml")]) == 2
