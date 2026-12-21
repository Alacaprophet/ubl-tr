"""e-Fatura / e-Arşiv (UBL-TR) okuma, kontrol ve görüntüleme.

    >>> from ubl_tr import oku, kontrol_et
    >>> f = oku(open("fatura.xml", "rb").read())        # doctest: +SKIP
    >>> f.fatura_no, f.odenecek_tutar                  # doctest: +SKIP
    ('ABC2026000000001', Decimal('1416.00'))
"""

from .html import basit_html, html
from .kontrol import Bulgu, kontrol_et
from .model import Fatura, Satir, Taraf, Vergi
from .okuyucu import FaturaOkunamadi, oku

__version__ = "0.1.0"

__all__ = [
    "oku", "kontrol_et", "html", "basit_html", "FaturaOkunamadi",
    "Fatura", "Satir", "Taraf", "Vergi", "Bulgu",
]
