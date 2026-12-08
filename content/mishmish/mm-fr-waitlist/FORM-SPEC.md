# Google Form spec: MishMish FR feature waitlist (/mm-fr/)

Task: prop:apps:mm-fr-next-feature-waitlist:2026-12-08 · written 2026-12-08 · status: **spec only, form not created yet**.
Owner of the form: the brand mailbox **ope.kokolabs@gmail.com** (created by the Windows coordinator from its browser; worker sessions have no browser).

## Settings
- Title: `MishMish : être prévenu(e)`
- Description (verbatim):
  > Deux fonctions auxquelles nous réfléchissons pour MishMish. Aucune n'existe encore. Laissez votre adresse et nous vous préviendrons si l'une d'elles voit le jour. S'inscrire ne vous engage à rien. Nous utilisons votre adresse uniquement pour vous parler de ces deux fonctions ; écrivez « stop » à ope.kokolabs@gmail.com et nous la supprimons. Projet indépendant de Karim Krayem, Belgique.
- Language: French. Collect email addresses: **off** (question 1 collects it, so respondents don't need a Google account). "Limit to 1 response": **off** (it would force a Google sign-in).
- Responses: link to a Google Sheet in the same mailbox (`mm-fr-waitlist responses`), for counting.
- No prices, no amounts, no pre-order, no "gratuit" claim about MishMish, no religious claims.

## Questions (exact wording and option texts; the page pre-fills Q2 and Q5 by these exact strings)
1. **Votre adresse e-mail** · short answer · required · response validation: Text → Email address.
2. **Quelle fonction vous intéresse ?** · multiple choice (one answer) · required · options, verbatim:
   - `A : un verset ou un dhikr du jour sur l'écran d'accueil`
   - `B : verrouiller mes applis à l'heure de la prière, automatiquement`
   - `Les deux`
3. **Envisageriez-vous un plan payant pour cette fonction ?** · multiple choice · required · options: `oui` / `non` / `ça dépend`.
   No amounts. Amounts may be added only if enterprise number 1046.060.173 is active **and** the owner has lifted the free-only rule for venture pages by then (neither was true on 2026-12-08 per KNOWN_ISSUES.md).
4. **Qu'est-ce qui vous la ferait utiliser tous les jours ?** · paragraph · optional.
5. **Code de provenance (laissez tel quel)** · short answer · optional. Pre-filled by the page from `?src=`; `direct` when absent.

## Wiring the page to the form (one small change, then site-check again)
1. In the form: ⋮ → *Get pre-filled link*, fill Q2 with option A and Q5 with `test`, copy the link. It looks like
   `https://docs.google.com/forms/d/e/<FORM_ID>/viewform?usp=pp_url&entry.<N2>=A+:+un+verset...&entry.<N5>=test`.
2. In `mm-fr/index.html`, on `<a id="mmfr-cta">` set:
   - `data-form="https://docs.google.com/forms/d/e/<FORM_ID>/viewform"` (exact shape; anything else is ignored by mm-fr.js and the e-mail fallback stays on),
   - `data-entry-choice="entry.<N2>"`, `data-entry-src="entry.<N5>"`.
3. Push the review branch; site-check re-runs; the design review checks the CTA note now says "formulaire Google Forms".

Until step 2 is done the page still works: the button opens an e-mail to ope.kokolabs@gmail.com with subject
`mm-fr liste [choix=A|B|AB|non-choisi] [src=<src>]` and the paid-plan and daily-use questions in the body.

## Counting (for the 2026-12-29 readout)
- Signups = unique e-mail addresses across form responses **plus** e-mails with subject prefix `mm-fr liste` (dedupe by address; drop "stop" requests from the count but report them).
- Choice share: A counts A + Les deux; B counts B + Les deux; report "Les deux" separately too. Preferred feature = the one with ≥ 60% of signups choosing it **exclusively** (A vs B only, "Les deux" excluded from the denominator); report both ways.
- Per channel: group by Q5 / `[src=...]`.
- Paid intent: share of oui / ça dépend / non per feature. This is stated intent, not willingness to pay.
