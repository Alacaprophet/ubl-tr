# Değişiklikler

Biçim [Keep a Changelog](https://keepachangelog.com/tr-TR/1.1.0/) ve
[Semantic Versioning](https://semver.org/lang/tr/) kurallarına uyar.

## [0.1.0] - 2026-12-20

İlk sürüm.

### Eklendi
- UBL-TR fatura okuma: kimlik alanları, satıcı/alıcı (şirket ve şahıs), satırlar,
  iskonto, vergiler, tevkifat, yasal toplamlar, notlar, gömülü XSLT
- İş kuralı kontrolleri (fatura no, ETTN, tarih, VKN/TCKN, toplamlar, tevkifat)
- HTML görüntü: gömülü XSLT (lxml, korumalı) ya da sade görünüm
- `ubl-tr` komut satırı: ozet, kontrol, html, json, xslt
