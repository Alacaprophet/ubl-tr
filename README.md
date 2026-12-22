# ubl-tr

[![CI](https://github.com/Alacaprophet/ubl-tr/actions/workflows/ci.yml/badge.svg)](https://github.com/Alacaprophet/ubl-tr/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/ubl-tr)](https://pypi.org/project/ubl-tr/)

**e-Fatura ve e-Arşiv fatura XML'lerini (UBL-TR) okumak, kontrol etmek ve
görüntülemek için Python kütüphanesi ve komut satırı aracı.**

Entegratörden gelen ya da kendi ürettiğiniz fatura XML'ini satıcı, alıcı,
satırlar, vergiler ve toplamlarla birlikte Python nesnesine çevirir. Fatura
no biçimi, ETTN, VKN/TCKN kontrol hanesi ve toplamların tutarlılığını
kontrol eder. İçindeki XSLT şablonuyla faturayı HTML olarak gösterir.

*English summary [below](#english).*

```console
$ ubl-tr kontrol gelen/*.xml
gelen/ABC2026000000001.xml: sorun yok
gelen/XYZ2026000000318.xml: HATA [TOPLAM_SATIR] Satır tutarları toplamı 310.00, mal/hizmet toplamı 300.00
gelen/XYZ2026000000318.xml: HATA [SATICI_VKN] Satıcı VKN geçersiz: 1234567891

$ ubl-tr html fatura.xml -o fatura.html
```

## Kurulum

```bash
pip install ubl-tr            # okuma ve kontrol, tek bağımlılık tr-validators
pip install "ubl-tr[html]"    # gömülü XSLT ile HTML görüntü için lxml de kurar
pipx install "ubl-tr[html]"   # sadece komut satırı aracı için
```

Windows, macOS ve Linux'ta çalışır. `pip install` sonrası `ubl-tr` komutu
bulunamıyorsa (Windows'ta sık olur, pip komutu PATH'te olmayan bir klasöre koyar)
`python -m ubl_tr ozet fatura.xml` yazın ya da [pipx](https://pipx.pypa.io/) ile kurun.

## Kullanım

### Python

```python
from ubl_tr import oku, kontrol_et

f = oku(open("fatura.xml", "rb").read())    # ya da oku(pathlib.Path("fatura.xml"))

f.fatura_no            # 'ABC2026000000001'
f.ettn                 # 'f47ac10b-58cc-4372-a567-0e02b2c3d479'
f.profil, f.tip        # ('TEMELFATURA', 'SATIS')
f.tarih                # '2026-12-18'
f.satici.unvan         # 'Örnek Bilişim Ltd. Şti.'
f.satici.vkn_tckn      # '1588139985'
f.alici.unvan          # 'Ayşe Yılmaz'  (şahıslarda ad + soyad)
f.toplam_vergi         # Decimal('236.00')
f.odenecek_tutar       # Decimal('1416.00')

for s in f.satirlar:
    print(s.sira, s.ad, s.miktar, s.birim, s.birim_fiyat, s.tutar)

for b in kontrol_et(f):
    print(b.seviye, b.kod, b.mesaj)
```

Tutarlar `Decimal`, eksik alanlar `None` olarak gelir.

### HTML görüntü

```python
from ubl_tr import html

open("fatura.html", "w", encoding="utf-8").write(html(pathlib.Path("fatura.xml")))
```

Faturanın içinde entegratörün koyduğu XSLT şablonu varsa ve `lxml`
kuruluysa, görüntü portalda gördüğünüzün aynısı olur. Şablon yoksa
bağımlılıksız sade bir görünüm üretilir.

Gömülü şablon faturayı gönderen tarafın elinde olduğu için güvenilmeyen
içerik olarak ele alınır: dosya sistemi ve ağ erişimi kapalıdır.

### Komut satırı

```bash
ubl-tr ozet fatura.xml                 # kısa özet
ubl-tr kontrol *.xml                   # hata varsa çıkış kodu 1
ubl-tr html fatura.xml -o fatura.html
ubl-tr html fatura.xml --basit         # gömülü şablonu kullanma
ubl-tr json fatura.xml                 # başka sistemlere aktarmak için
ubl-tr xslt fatura.xml -o sablon.xslt  # gömülü şablonu dışarı çıkar
```

## Kontroller

| Kod | Seviye | Ne |
|---|---|---|
| `NO_BICIM` | hata | Fatura no 3 karakter seri + yıl + 9 hane değil (ör. `ABC2026000000001`) |
| `NO_YIL` | uyarı | Fatura no'daki yıl fatura tarihiyle uyuşmuyor |
| `ETTN_BICIM` | hata | ETTN geçerli bir UUID değil |
| `TARIH` | hata | Fatura tarihi geçersiz |
| `SATICI_VKN`, `ALICI_TCKN` ... | hata | Kontrol hanesi tutmuyor |
| `SATIR_TUTAR` | uyarı | miktar × fiyat - iskonto ≠ satır tutarı |
| `SATIR_VERGI`, `VERGI_HESAP` | uyarı | matrah × oran ≠ vergi tutarı |
| `TOPLAM_SATIR` | hata | Satır toplamı ≠ mal/hizmet toplamı |
| `TOPLAM_VERGI_DAHIL` | hata | Vergi hariç + vergiler ≠ vergi dahil |
| `TOPLAM_ODENECEK` | uyarı | Vergi dahil - tevkifat ≠ ödenecek |
| `TEVKIFAT_YOK` | hata | Tip TEVKIFAT ama tevkifat bilgisi yok |
| `SATIR_SAYISI` | uyarı | LineCountNumeric satır sayısıyla uyuşmuyor |
| `PROFIL`, `TIP` | uyarı | Bilinmeyen senaryo ya da fatura tipi |

Toplam kontrollerinde satır başına 1 kuruşluk yuvarlama toleransı var.

**Bu bir şema (XSD/Schematron) doğrulaması değildir.** GİB'e giden
faturanın şemaya uygunluğunu entegratörünüz zaten kontrol eder. Buradaki
kontroller, muhasebeye girmeden önce gelen faturalarda ve kendi ürettiğiniz
XML'lerde sık görülen hataları yakalamak içindir. İmza (XAdES) doğrulanmaz.

## Sık sorulan sorular

**e-Fatura XML dosyası nasıl açılır / görüntülenir?**
`pip install "ubl-tr[html]"`, sonra `ubl-tr html fatura.xml -o fatura.html`
ve HTML dosyasını tarayıcıda açın. Fatura içindeki şablon kullanılır.

**Python ile e-Fatura XML'i nasıl okunur?**
`from ubl_tr import oku; f = oku(open("fatura.xml","rb").read())`. Namespace,
`cac:`/`cbc:` yolları ve şahıs/şirket ayrımıyla uğraşmanıza gerek kalmaz.

**Gelen faturaları muhasebe programına aktarmak için kullanılabilir mi?**
Evet. `ubl-tr json` ya da Python API ile alanları alıp kendi sisteminize
yazabilirsiniz. Toplu kontrol için `ubl-tr kontrol klasor/*.xml`.

**e-Arşiv faturaları da okunuyor mu?**
Evet, e-Arşiv de UBL-TR biçimindedir (`ProfileID` = `EARSIVFATURA`).

**Fatura numarası formatı nedir?**
16 karakter: 3 harf/rakamlık seri, 4 haneli yıl, 9 haneli sıra numarası.
Örnek: `ABC2026000000001`.

**ETTN nedir?**
Evrensel Tekil Tanımlama Numarası; faturanın UUID'si (`cbc:UUID`).

## Katkı

Farklı entegratörlerin ürettiği gerçek faturalar arasında küçük farklar
olabiliyor. Okunamayan ya da yanlış okunan bir alan görürseniz issue açın;
örnek XML eklerken **VKN, TCKN, unvan, adres ve tutarları değiştirin.**
Ayrıntılar [CONTRIBUTING.md](CONTRIBUTING.md) içinde.

Bu proje GİB ile bağlantılı değildir.

---

## English

**Read, check and render Turkish e-invoices (e-Fatura / e-Arşiv, UBL-TR).**
Parses the invoice XML into Python objects (parties, lines, taxes,
withholding, totals as `Decimal`), runs business-rule checks (invoice number
format, ETTN/UUID, Turkish tax ID checksums, totals consistency), and renders
HTML using the XSLT embedded in the invoice (sandboxed, no file or network
access) or a built-in fallback view.

```bash
pip install "ubl-tr[html]"
ubl-tr kontrol invoices/*.xml
ubl-tr html invoice.xml -o invoice.html
```

## Lisans

MIT
