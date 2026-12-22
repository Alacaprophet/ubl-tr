"""Komut satırı:

    ubl-tr ozet fatura.xml               # kısa özet
    ubl-tr kontrol *.xml                 # iş kuralı kontrolleri (hata varsa çıkış kodu 1)
    ubl-tr html fatura.xml -o fatura.html
    ubl-tr json fatura.xml
    ubl-tr xslt fatura.xml -o sablon.xslt   # gömülü şablonu çıkar
"""

import argparse
import dataclasses
import json
import sys
from decimal import Decimal

from . import FaturaOkunamadi, __version__, html, kontrol_et, oku
from ._console import setup_stdio


def _oku(yol):
    with open(yol, "rb") as fh:
        return fh.read()


def _yaz(icerik, cikti):
    if cikti:
        mod = "wb" if isinstance(icerik, bytes) else "w"
        with open(cikti, mod, **({} if mod == "wb" else {"encoding": "utf-8"})) as fh:
            fh.write(icerik)
    elif isinstance(icerik, bytes):
        sys.stdout.buffer.write(icerik)
    else:
        sys.stdout.write(icerik)


def _json_default(o):
    if isinstance(o, Decimal):
        return str(o)
    if isinstance(o, bytes):
        return None
    raise TypeError(type(o))


def cmd_ozet(args):
    for yol in args.dosyalar:
        f = oku(_oku(yol))
        print("%s  %s  %s  %s" % (f.fatura_no, f.tarih, f.profil, f.tip))
        print("  Satıcı: %s (%s %s)" % (f.satici.unvan, f.satici.kimlik_turu, f.satici.vkn_tckn))
        print("  Alıcı : %s (%s %s)" % (f.alici.unvan, f.alici.kimlik_turu, f.alici.vkn_tckn))
        print("  %d satır, vergi %s, ödenecek %s %s" % (
            len(f.satirlar), f.toplam_vergi, f.odenecek_tutar, f.para_birimi or ""))
    return 0


def cmd_kontrol(args):
    hata_var = False
    for yol in args.dosyalar:
        try:
            bulgular = kontrol_et(oku(_oku(yol)))
        except FaturaOkunamadi as e:
            print("%s: HATA %s" % (yol, e))
            hata_var = True
            continue
        if not bulgular:
            print("%s: sorun yok" % yol)
        for b in bulgular:
            print("%s: %s [%s] %s" % (yol, b.seviye.upper(), b.kod, b.mesaj))
            hata_var = hata_var or b.seviye == "hata"
    return 1 if hata_var else 0


def cmd_html(args):
    _yaz(html(_oku(args.dosya), sablon=not args.basit), args.output)
    return 0


def cmd_json(args):
    f = oku(_oku(args.dosya))
    veri = dataclasses.asdict(f)
    veri.pop("xslt", None)
    veri["xslt_var"] = f.xslt is not None
    _yaz(json.dumps(veri, ensure_ascii=False, indent=2, default=_json_default) + "\n", args.output)
    return 0


def cmd_xslt(args):
    f = oku(_oku(args.dosya))
    if not f.xslt:
        print("ubl-tr: faturada gömülü XSLT yok", file=sys.stderr)
        return 1
    _yaz(f.xslt, args.output)
    return 0


def main(argv=None):
    setup_stdio()
    p = argparse.ArgumentParser(prog="ubl-tr", description="e-Fatura / e-Arşiv (UBL-TR) araçları")
    p.add_argument("--version", action="version", version="%(prog)s " + __version__)
    sub = p.add_subparsers(dest="komut")

    s = sub.add_parser("ozet", help="kısa özet")
    s.add_argument("dosyalar", nargs="+")
    s.set_defaults(func=cmd_ozet)

    s = sub.add_parser("kontrol", help="iş kuralı kontrolleri")
    s.add_argument("dosyalar", nargs="+")
    s.set_defaults(func=cmd_kontrol)

    s = sub.add_parser("html", help="HTML görüntü")
    s.add_argument("dosya")
    s.add_argument("-o", "--output")
    s.add_argument("--basit", action="store_true", help="gömülü şablonu kullanma")
    s.set_defaults(func=cmd_html)

    s = sub.add_parser("json", help="JSON çıktı")
    s.add_argument("dosya")
    s.add_argument("-o", "--output")
    s.set_defaults(func=cmd_json)

    s = sub.add_parser("xslt", help="gömülü XSLT şablonunu çıkar")
    s.add_argument("dosya")
    s.add_argument("-o", "--output")
    s.set_defaults(func=cmd_xslt)

    args = p.parse_args(argv)
    if not getattr(args, "func", None):
        p.print_help()
        return 2
    try:
        return args.func(args)
    except FaturaOkunamadi as e:
        print("ubl-tr: %s" % e, file=sys.stderr)
        return 1
    except OSError as e:
        print("ubl-tr: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
