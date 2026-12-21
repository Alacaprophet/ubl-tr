"""Fatura üzerinde iş kuralı kontrolleri.

Bu bir XSD/Schematron doğrulaması değildir; GİB'e gönderilen faturanın
şemaya uygunluğunu entegratörünüz zaten kontrol eder. Buradaki kontroller
gelen faturalarda ve kendi ürettiğiniz XML'lerde sık rastlanan hataları
yakalamak için: yanlış fatura no biçimi, kontrol hanesi tutmayan VKN,
birbirini tutmayan toplamlar gibi.
"""

import datetime as dt
import re
from collections import namedtuple
from decimal import Decimal

from tr_validators import is_valid_tckn, is_valid_vkn

Bulgu = namedtuple("Bulgu", "seviye kod mesaj")   # seviye: "hata" ya da "uyari"

PROFILLER = {
    "TEMELFATURA", "TICARIFATURA", "EARSIVFATURA", "IHRACAT",
    "YOLCUBERABERFATURA", "KAMU", "HKS", "ENERJI", "ILAC_TIBBICIHAZ",
    "YATIRIMTESVIK", "IDIS",
}
TIPLER = {
    "SATIS", "IADE", "TEVKIFAT", "TEVKIFATIADE", "ISTISNA", "OZELMATRAH",
    "IHRACKAYITLI", "SGK", "KOMISYONCU", "KONAKLAMAVERGISI", "SARJ", "SARJANLIK",
    "TEKNOLOJIDESTEK", "YTBSATIS", "YTBIADE", "YTBISTISNA", "YTBTEVKIFAT",
    "YTBTEVKIFATIADE", "HKSSATIS", "HKSKOMISYONCU",
}

_FATURA_NO = re.compile(r"^[A-Z0-9]{3}20\d{2}\d{9}$")
_UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
KURUS = Decimal("0.01")


def _yakin(a, b, tolerans):
    return a is not None and b is not None and abs(a - b) <= tolerans


_ROL_ADI = {"SATICI": "Satıcı", "ALICI": "Alıcı"}


def _taraf_kontrol(taraf, rol):
    ad = _ROL_ADI[rol]
    if not taraf.vkn_tckn:
        yield Bulgu("hata", rol + "_KIMLIK_YOK", "%s VKN/TCKN bulunamadı" % ad)
        return
    n = taraf.vkn_tckn
    if taraf.kimlik_turu == "VKN" and not is_valid_vkn(n):
        yield Bulgu("hata", rol + "_VKN", "%s VKN geçersiz: %s" % (ad, n))
    elif taraf.kimlik_turu == "TCKN" and not is_valid_tckn(n):
        yield Bulgu("hata", rol + "_TCKN", "%s TCKN geçersiz: %s" % (ad, n))
    if not taraf.unvan:
        yield Bulgu("uyari", rol + "_UNVAN_YOK", "%s unvan/ad bilgisi yok" % ad)


def kontrol_et(f):
    """Fatura için Bulgu listesi döndürür. Boş liste: sorun bulunamadı."""
    b = []

    # --- kimlik alanları ---
    if not f.fatura_no:
        b.append(Bulgu("hata", "NO_YOK", "Fatura numarası yok"))
    elif not _FATURA_NO.match(f.fatura_no):
        b.append(Bulgu("hata", "NO_BICIM",
                       "Fatura no '%s' biçime uymuyor (3 karakter seri + yıl + 9 hane sıra, ör. ABC2026000000001)"
                       % f.fatura_no))
    elif f.tarih and f.fatura_no[3:7] != f.tarih[:4]:
        b.append(Bulgu("uyari", "NO_YIL", "Fatura no yılı (%s) fatura tarihiyle (%s) uyuşmuyor"
                       % (f.fatura_no[3:7], f.tarih)))

    if not f.ettn:
        b.append(Bulgu("hata", "ETTN_YOK", "ETTN (UUID) yok"))
    elif not _UUID.match(f.ettn):
        b.append(Bulgu("hata", "ETTN_BICIM", "ETTN geçerli bir UUID değil: %s" % f.ettn))

    if f.tarih:
        try:
            dt.date.fromisoformat(f.tarih)
        except ValueError:
            b.append(Bulgu("hata", "TARIH", "Fatura tarihi geçersiz: %s" % f.tarih))
    else:
        b.append(Bulgu("hata", "TARIH_YOK", "Fatura tarihi yok"))

    if f.profil and f.profil not in PROFILLER:
        b.append(Bulgu("uyari", "PROFIL", "Bilinmeyen senaryo (ProfileID): %s" % f.profil))
    if f.tip and f.tip not in TIPLER:
        b.append(Bulgu("uyari", "TIP", "Bilinmeyen fatura tipi: %s" % f.tip))
    if f.ozellestirme and not f.ozellestirme.startswith("TR1.2"):
        b.append(Bulgu("uyari", "OZELLESTIRME", "CustomizationID beklenen TR1.2 değil: %s" % f.ozellestirme))

    b.extend(_taraf_kontrol(f.satici, "SATICI"))
    b.extend(_taraf_kontrol(f.alici, "ALICI"))

    # --- satırlar ve toplamlar ---
    if not f.satirlar:
        b.append(Bulgu("hata", "SATIR_YOK", "Faturada satır yok"))
    if f.satir_sayisi is not None and f.satir_sayisi != len(f.satirlar):
        b.append(Bulgu("uyari", "SATIR_SAYISI", "LineCountNumeric %d ama %d satır var"
                       % (f.satir_sayisi, len(f.satirlar))))

    # Satır bazında yuvarlama birikebildiği için toleransı satır sayısıyla büyütüyoruz
    tol = KURUS * max(1, len(f.satirlar))

    for s in f.satirlar:
        if s.miktar is not None and s.birim_fiyat is not None and s.tutar is not None:
            beklenen = s.miktar * s.birim_fiyat - s.iskonto
            if not _yakin(beklenen, s.tutar, KURUS):
                b.append(Bulgu("uyari", "SATIR_TUTAR",
                               "%s. satır: miktar × fiyat - iskonto = %s, satır tutarı %s"
                               % (s.sira, beklenen.quantize(KURUS), s.tutar)))
        for v in s.vergiler:
            if v.oran is not None and v.matrah is not None and v.tutar is not None:
                if not _yakin(v.matrah * v.oran / 100, v.tutar, KURUS):
                    b.append(Bulgu("uyari", "SATIR_VERGI", "%s. satır: %%%s vergi %s olmalı, %s yazılmış"
                                   % (s.sira, v.oran, (v.matrah * v.oran / 100).quantize(KURUS), v.tutar)))

    satir_toplam = sum((s.tutar or 0 for s in f.satirlar), Decimal(0))
    if f.mal_hizmet_toplam is not None and f.satirlar and not _yakin(satir_toplam, f.mal_hizmet_toplam, tol):
        b.append(Bulgu("hata", "TOPLAM_SATIR", "Satır tutarları toplamı %s, mal/hizmet toplamı %s"
                       % (satir_toplam, f.mal_hizmet_toplam)))

    for v in f.vergiler:
        if v.oran is not None and v.matrah is not None and v.tutar is not None:
            if not _yakin(v.matrah * v.oran / 100, v.tutar, tol):
                b.append(Bulgu("uyari", "VERGI_HESAP", "%s %%%s: matrah %s için vergi %s olmalı, %s yazılmış"
                               % (v.ad or v.kod, v.oran, v.matrah, (v.matrah * v.oran / 100).quantize(KURUS), v.tutar)))

    if f.vergi_haric_tutar is not None and f.vergi_dahil_tutar is not None:
        beklenen = f.vergi_haric_tutar + f.toplam_vergi
        if not _yakin(beklenen, f.vergi_dahil_tutar, tol):
            b.append(Bulgu("hata", "TOPLAM_VERGI_DAHIL", "Vergi hariç %s + vergiler %s = %s, vergi dahil tutar %s"
                           % (f.vergi_haric_tutar, f.toplam_vergi, beklenen, f.vergi_dahil_tutar)))

    if f.vergi_dahil_tutar is not None and f.odenecek_tutar is not None:
        beklenen = f.vergi_dahil_tutar - f.toplam_tevkifat
        if not _yakin(beklenen, f.odenecek_tutar, tol):
            b.append(Bulgu("uyari", "TOPLAM_ODENECEK", "Vergi dahil %s - tevkifat %s = %s, ödenecek tutar %s"
                           % (f.vergi_dahil_tutar, f.toplam_tevkifat, beklenen, f.odenecek_tutar)))

    if f.tip == "TEVKIFAT" and not f.tevkifatlar:
        b.append(Bulgu("hata", "TEVKIFAT_YOK", "Fatura tipi TEVKIFAT ama WithholdingTaxTotal yok"))
    return b
