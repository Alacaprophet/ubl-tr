from dataclasses import dataclass, field
from decimal import Decimal
from typing import List, Optional


@dataclass
class Taraf:
    """Satıcı ya da alıcı."""
    vkn_tckn: Optional[str] = None
    kimlik_turu: Optional[str] = None      # "VKN" ya da "TCKN"
    unvan: Optional[str] = None            # şirket adı ya da "Ad Soyad"
    vergi_dairesi: Optional[str] = None
    adres: Optional[str] = None
    il: Optional[str] = None
    ilce: Optional[str] = None
    ulke: Optional[str] = None
    eposta: Optional[str] = None
    telefon: Optional[str] = None


@dataclass
class Vergi:
    kod: Optional[str]                     # "0015" = KDV
    ad: Optional[str]
    oran: Optional[Decimal]
    matrah: Optional[Decimal]
    tutar: Optional[Decimal]


@dataclass
class Satir:
    sira: Optional[str]
    ad: Optional[str]
    miktar: Optional[Decimal]
    birim: Optional[str]                   # UN/ECE kodu: C62 = adet, KGM = kg ...
    birim_fiyat: Optional[Decimal]
    tutar: Optional[Decimal]               # vergiler hariç satır tutarı
    iskonto: Decimal = Decimal(0)
    vergiler: List[Vergi] = field(default_factory=list)


@dataclass
class Fatura:
    fatura_no: Optional[str] = None
    ettn: Optional[str] = None
    profil: Optional[str] = None           # TEMELFATURA, TICARIFATURA, EARSIVFATURA ...
    tip: Optional[str] = None              # SATIS, IADE, TEVKIFAT, ISTISNA ...
    ozellestirme: Optional[str] = None     # TR1.2
    tarih: Optional[str] = None            # YYYY-AA-GG
    saat: Optional[str] = None
    para_birimi: Optional[str] = None
    notlar: List[str] = field(default_factory=list)
    satici: Taraf = field(default_factory=Taraf)
    alici: Taraf = field(default_factory=Taraf)
    satirlar: List[Satir] = field(default_factory=list)
    vergiler: List[Vergi] = field(default_factory=list)
    tevkifatlar: List[Vergi] = field(default_factory=list)
    satir_sayisi: Optional[int] = None     # LineCountNumeric
    mal_hizmet_toplam: Optional[Decimal] = None     # LineExtensionAmount
    vergi_haric_tutar: Optional[Decimal] = None     # TaxExclusiveAmount
    vergi_dahil_tutar: Optional[Decimal] = None     # TaxInclusiveAmount
    toplam_iskonto: Optional[Decimal] = None        # AllowanceTotalAmount
    odenecek_tutar: Optional[Decimal] = None        # PayableAmount
    xslt: Optional[bytes] = field(default=None, repr=False)

    @property
    def toplam_vergi(self):
        return sum((v.tutar or 0 for v in self.vergiler), Decimal(0))

    @property
    def toplam_tevkifat(self):
        return sum((v.tutar or 0 for v in self.tevkifatlar), Decimal(0))
