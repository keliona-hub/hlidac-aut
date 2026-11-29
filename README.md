# Hlídač aut (Bazoš)

Každých ~10 minut zkontroluje auto.bazos.cz podle vašich filtrů a nové inzeráty pošle e-mailem
(s fotkou, cenou, rokem, nájezdem a odkazem). Běží zdarma v cloudu přes GitHub Actions.

## Nasazení (jednorázově, ~5 minut)

1. Vytvořte na GitHubu **soukromý** repozitář a nahrajte do něj tyto soubory.
2. V repozitáři: **Settings → Secrets and variables → Actions → New repository secret** a přidejte:

   | Název | Hodnota |
   |---|---|
   | `SMTP_USER` | e-mail, ze kterého se posílá (např. váš účet na Seznamu) |
   | `SMTP_PASS` | heslo k tomuto e-mailu (u Seznamu s dvoufázovým ověřením „heslo pro aplikace“) |
   | `EMAIL_TO`  | kam chodí upozornění (může být víc adres oddělených čárkou) |
   | `SMTP_HOST` | `smtp.seznam.cz` (Gmail: `smtp.gmail.com`) |
   | `SMTP_PORT` | `465` |

3. **Actions → Hlídač aut → Run workflow.** První běh si jen zapamatuje stávající inzeráty,
   další běhy už posílají e-mail jen na nové.

## Úprava hledání

Upravte `config.yaml` přímo na GitHubu (ikona tužky) a uložte; změna platí od dalšího běhu.
Nové hledání se při prvním běhu taky jen „naučí“ stávající inzeráty, e-mail nepošle.

## Lokální vyzkoušení

```bash
pip install -r requirements.txt
python hlidac.py --dry-run   # vypíše shody a uloží náhled e-mailu, nic neposílá
```

## Poznámky

- Rok a nájezd se odhadují z textu inzerátu. Když v něm nejsou, inzerát se nevyřadí.
- GitHub pozastaví naplánované běhy, pokud v repozitáři 60 dní nebyla žádná aktivita.
  Tady to nehrozí, protože každý běh ukládá `seen.json`.
