"""UBL-TR fatura XML'ini Fatura nesnesine çevirir.

Sadece standart kütüphane (xml.etree) kullanıyoruz. İmzalı faturalarda
ext:UBLExtensions içindeki XAdES imzası okunmaz, doğrulanmaz.
"""

import base64
import binascii
import re
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation

from .model import Fatura, Satir, Taraf, Vergi

NS = {
    "inv": "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2",
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
}


class FaturaOkunamadi(ValueError):
    pass


def _metin(el, yol):
    if el is None:
        return None
    x = el.find(yol, NS)
    if x is None or x.text is None:
        return None
    return x.text.strip() or None


def _tutar(el, yol):
    s = _metin(el, yol)
    if s is None:
        return None
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def _taraf(party):
    t = Taraf()
    if party is None:
        return t

    for pid in party.findall("cac:PartyIdentification/cbc:ID", NS):
        sema = (pid.get("schemeID") or "").upper()
        if sema in ("VKN", "TCKN") and pid.text:
            t.vkn_tckn, t.kimlik_turu = pid.text.strip(), sema
            break

    unvan = _metin(party, "cac:PartyName/cbc:Name")
    if not unvan:
        ad = _metin(party, "cac:Person/cbc:FirstName")
        soyad = _metin(party, "cac:Person/cbc:FamilyName")
        unvan = " ".join(p for p in (ad, soyad) if p) or None
    t.unvan = unvan

    t.vergi_dairesi = _metin(party, "cac:PartyTaxScheme/cac:TaxScheme/cbc:Name")
    adres = party.find("cac:PostalAddress", NS)
    if adres is not None:
        parcalar = [
            _metin(adres, "cbc:StreetName"),
            _metin(adres, "cbc:BuildingNumber"),
            _metin(adres, "cbc:CitySubdivisionName"),
            _metin(adres, "cbc:CityName"),
        ]
        t.adres = ", ".join(p for p in parcalar if p) or None
        t.ilce = _metin(adres, "cbc:CitySubdivisionName")
        t.il = _metin(adres, "cbc:CityName")
        t.ulke = _metin(adres, "cac:Country/cbc:Name")
    t.eposta = _metin(party, "cac:Contact/cbc:ElectronicMail")
    t.telefon = _metin(party, "cac:Contact/cbc:Telephone")
    return t


def _vergiler(tax_total):
    if tax_total is None:
        return []
    sonuc = []
    for st in tax_total.findall("cac:TaxSubtotal", NS):
        sonuc.append(Vergi(
            kod=_metin(st, "cac:TaxCategory/cac:TaxScheme/cbc:TaxTypeCode"),
            ad=_metin(st, "cac:TaxCategory/cac:TaxScheme/cbc:Name"),
            oran=_tutar(st, "cbc:Percent"),
            matrah=_tutar(st, "cbc:TaxableAmount"),
            tutar=_tutar(st, "cbc:TaxAmount"),
        ))
    return sonuc


def _xslt(root):
    """Faturanın içine gömülü görüntüleme şablonunu (XSLT) bulur.

    Entegratörler şablonu cac:AdditionalDocumentReference içinde base64
    olarak taşır. Dosya adı .xslt ile biter ya da mimeCode text/xml olur.
    """
    for ref in root.findall("cac:AdditionalDocumentReference", NS):
        obj = ref.find("cac:Attachment/cbc:EmbeddedDocumentBinaryObject", NS)
        if obj is None or not obj.text:
            continue
        ad = (obj.get("filename") or "").lower()
        tur = (_metin(ref, "cbc:DocumentType") or "").upper()
        if ad.endswith((".xslt", ".xsl")) or tur == "XSLT":
            try:
                return base64.b64decode(re.sub(r"\s+", "", obj.text))
            except (binascii.Error, ValueError):
                return None
    return None


def oku(xml):
    """bytes, str ya da dosya yolu alır, Fatura döndürür.

    Dosya yolu vermek için pathlib.Path ya da os.fspath edilebilir bir şey
    kullanın; düz str, XML içeriği olarak yorumlanır.
    """
    if hasattr(xml, "__fspath__"):
        with open(xml, "rb") as f:
            xml = f.read()
    if isinstance(xml, str):
        xml = xml.encode("utf-8")
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as e:
        raise FaturaOkunamadi("XML okunamadı: %s" % e) from None
    if root.tag != "{%s}Invoice" % NS["inv"]:
        raise FaturaOkunamadi("UBL Invoice değil (kök eleman: %s)" % root.tag)

    f = Fatura(
        fatura_no=_metin(root, "cbc:ID"),
        ettn=_metin(root, "cbc:UUID"),
        profil=_metin(root, "cbc:ProfileID"),
        tip=_metin(root, "cbc:InvoiceTypeCode"),
        ozellestirme=_metin(root, "cbc:CustomizationID"),
        tarih=_metin(root, "cbc:IssueDate"),
        saat=_metin(root, "cbc:IssueTime"),
        para_birimi=_metin(root, "cbc:DocumentCurrencyCode"),
        notlar=[n.text.strip() for n in root.findall("cbc:Note", NS) if n.text and n.text.strip()],
        satici=_taraf(root.find("cac:AccountingSupplierParty/cac:Party", NS)),
        alici=_taraf(root.find("cac:AccountingCustomerParty/cac:Party", NS)),
        xslt=_xslt(root),
    )

    sayi = _metin(root, "cbc:LineCountNumeric")
    f.satir_sayisi = int(sayi) if sayi and sayi.isdigit() else None

    for tt in root.findall("cac:TaxTotal", NS):
        f.vergiler.extend(_vergiler(tt))
    for wt in root.findall("cac:WithholdingTaxTotal", NS):
        f.tevkifatlar.extend(_vergiler(wt))

    lmt = root.find("cac:LegalMonetaryTotal", NS)
    f.mal_hizmet_toplam = _tutar(lmt, "cbc:LineExtensionAmount")
    f.vergi_haric_tutar = _tutar(lmt, "cbc:TaxExclusiveAmount")
    f.vergi_dahil_tutar = _tutar(lmt, "cbc:TaxInclusiveAmount")
    f.toplam_iskonto = _tutar(lmt, "cbc:AllowanceTotalAmount")
    f.odenecek_tutar = _tutar(lmt, "cbc:PayableAmount")

    for line in root.findall("cac:InvoiceLine", NS):
        miktar_el = line.find("cbc:InvoicedQuantity", NS)
        iskonto = Decimal(0)
        for ac in line.findall("cac:AllowanceCharge", NS):
            if (_metin(ac, "cbc:ChargeIndicator") or "false").lower() == "false":
                iskonto += _tutar(ac, "cbc:Amount") or 0
        vergiler = []
        for tt in line.findall("cac:TaxTotal", NS):
            vergiler.extend(_vergiler(tt))
        f.satirlar.append(Satir(
            sira=_metin(line, "cbc:ID"),
            ad=_metin(line, "cac:Item/cbc:Name"),
            miktar=_tutar(line, "cbc:InvoicedQuantity"),
            birim=miktar_el.get("unitCode") if miktar_el is not None else None,
            birim_fiyat=_tutar(line, "cac:Price/cbc:PriceAmount"),
            tutar=_tutar(line, "cbc:LineExtensionAmount"),
            iskonto=iskonto,
            vergiler=vergiler,
        ))
    return f
