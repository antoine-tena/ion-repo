# ion-repo#T-414 · Django template: payments behind a provider switch, through the Outbox
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: todo
- **Opened**: 2026-11-02
- **Effort**: L · **Owner**: — · **Due**: —
- **Origin**: adoption of annski by ion-repo, 2026-11-02 · `annski/backend/core/stripe_client.py`, `annski/backend/core/helloasso_client.py`

annski takes payments with Stripe or HelloAsso, chosen by `PAYMENT_PROVIDER`
(`annski/backend/core/settings.py`), the other kept in reserve.
- [x] Amounts in integer cents everywhere ([ARGENT]), helpers in `annski/backend/core/money.py`.
- [x] Webhooks verified, recorded then handled in the Outbox, idempotent:
  `annski/backend/core/outbox/stripe_handlers.py`, refunds in
  `annski/backend/core/outbox/refunds.py` and `helloasso_refunds.py`.
- [x] An optional module of the template (`ion repo set payments=…`), off by default.
  Score side: ion-score#T-84.
- [ ] A checkout behind the switch: one function opens the payment with the provider that
  `PAYMENT_PROVIDER` names (today only the settings read it, the project writes its checkout), and
  the read-back of a HelloAsso order from its notification.
- [ ] A real run in both providers' test modes, no call to either has been made yet.
