# Katkı rehberi

```bash
pip install -e ".[html]" pytest
pytest
```

## Örnek fatura eklerken

Gerçek bir faturadan örnek ekleyecekseniz önce şunları değiştirin:
VKN/TCKN (`tr_validators.generate_vkn()` ile üretin), unvan, kişi adları, adres,
e-posta, telefon, IBAN, tutarlar, ETTN. İmza bloğunu (`ext:UBLExtensions`) silin.

## Kurallar

- Okuyucu standart kütüphaneyle çalışmalı; `lxml` sadece HTML için ve isteğe bağlı.
- Yeni bir kontrol eklerken: temiz örnek faturalarda bulgu üretmediğini test edin.
  Yanlış alarm veren kontrol kimsenin işine yaramaz.
- Bir kural mevzuata dayanıyorsa kaynağını PR açıklamasına yazın.

Katkıya açık konular: e-İrsaliye (DespatchAdvice) okuma, e-Müstahsil, ZIP içinden
toplu okuma, Excel'e aktarma, JavaScript sürümü.
