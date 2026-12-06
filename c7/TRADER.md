# c7 trader fields (the ONE place for the legal-notice placeholders)

The legal notice of `/c7/index.html` (FR, `#mentions`) and `/c7/en/index.html` (EN, `#legal`) sits between
`<!-- TRADER FIELDS -->` and `<!-- /TRADER FIELDS -->`. Every trader value in it is a token from the table
below; no other file holds trader data. **Do not put real values in this file or in the pages before the
enterprise number shows as active in the public BCE/KBO search.** This repository is public.

| Token | Occurrences | Value to fill on activation day | Where to read it |
|---|---|---|---|
| `[[ENTERPRISE_NUMBER_ACTIVE]]` | 2 per page (BCE row, and after "BE " in the VAT row) | the enterprise number, Belgian format `NNNN.NNN.NNN` | BCE public search, "Numéro d'entreprise", with status "Actif" |
| `[[GEOGRAPHIC_ADDRESS]]` | 1 per page | the registered address exactly as BCE shows it: `Street Number, Postcode City` (FR page may keep the same string; Belgium is implied by the page) | BCE public search, "Adresse du siège" / establishment unit |

BCE public search: https://kbopub.economie.fgov.be/kbopub/zoeknummerform.html

## Activation (one line, run from the repo root)

```sh
sed -i -e 's/\[\[ENTERPRISE_NUMBER_ACTIVE\]\]/NNNN.NNN.NNN/g' -e 's/\[\[GEOGRAPHIC_ADDRESS\]\]/Street Number, Postcode City/g' c7/index.html c7/en/index.html
```

Then check: `grep -rn '\[\[' c7/` returns only this file; the VAT row reads "BE NNNN.NNN.NNN" only if
BCE also shows the VAT registration (franchise regime) as active. If it does not, delete the sentence
"Numéro de TVA : BE …" / "VAT number: BE …" from the VAT row of both pages instead.
Publishing (integrate into `operator/pages`) still goes through the site-check and design review.
