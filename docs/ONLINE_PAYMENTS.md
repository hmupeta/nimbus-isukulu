# Online payments (mobile money and card)

**Read this first.** Parents can pay school fees from the app with MTN Mobile Money, Airtel Money, Zamtel Kwacha and
(optionally) a card. The system was tested end to end in **Test mode** (a built-in simulator) and against a **simulated Lipila
server** that checks every request, rejects bad keys and numbers, and is attacked with forged, replayed and stale callbacks.
It has NOT been tested against Lipila's real service. The Lipila request formats were taken from independent open-source
integrations (not Lipila's own documentation), so **confirm them against the API reference in your Lipila dashboard and
run the first payments in Lipila's sandbox**. The **card** request is the least certain part: leave card switched off until
it has worked in the sandbox.

## How a payment works (and why it is safe)
1. The parent presses **Pay now** on an invoice, picks a method, enters the amount and number.
2. The system asks the provider to send an approval request to that phone. Nothing is recorded yet.
3. The parent approves on the phone. The provider tells us (a callback), and the system also asks the provider every few seconds.
4. **Only when the provider itself confirms success** is a payment added to the invoice, exactly once, and a WhatsApp receipt is queued.
Safety rules built in:
- A callback is only a nudge. Even a correctly signed callback that claims success records nothing unless the provider's own
  status check says so. Callbacks must also carry the school's secret address and (if you set a secret) a valid signature
  that is not stale. Replays do nothing.
- Eight simultaneous confirmations of the same payment record one payment. Failures and timeouts record nothing.
- A late approval (after the request timed out, up to 24 hours) is still recorded when the provider confirms it.
- Only one waiting request per invoice at a time, so a parent cannot be charged twice by accident. If a parent pays twice by
  different routes (for example cash and mobile money) both are recorded and the attempt is flagged "Overpaid": refund it or keep it as credit.
- The amount is checked on the server (never more than the balance, minimum amount, partial payments can be switched off).
- Each online payment shows in the invoice like any other payment, with the provider's reference, so the bursar can match it
  to Lipila's statement. Online payments > Export CSV lists every attempt.
- If a browser is closed mid-payment, the background worker still confirms it within about a minute.
  The worker must be running: `& $py manage.py send_notifications` (it also sends WhatsApp messages).

## Step 1: Try it with no provider account (Test mode)
1. Admin > Online payments > Setup > Mode **Test** > Save.
2. Sign in as a parent, open a child, press **Pay now**. The last digits of the phone number choose the outcome:
   - ends in **111** (or anything else): succeeds the first time it is checked
   - ends in **404** or **002**: declined (insufficient funds)
   - ends in **500** or **003**: never answers. Use the **Simulate: approve / decline** buttons in the dialog, or let it time out.
3. Staff see every attempt under Online payments; the bursar can export them.
Use this to train staff and to rehearse before going live.

## Step 2: Get a Lipila account (the slow part)
- Register as a merchant with Lipila (lipila.io). Expect business verification (KYC) documents for the school.
- Ask for **sandbox** keys first. Note the API key, and whether they give a webhook (callback) secret.
- Confirm in their dashboard/documentation: the API base addresses, the collections endpoints, the status values, the
  callback signature scheme, the card endpoint, the **fees** (providers charge per transaction; the school absorbs it
  here, nothing extra is added for parents) and how and when money is paid out to the school's bank.
- If anything differs from what this system sends, tell us exactly what Lipila's reference says and we will adjust one file
  (`payments/gateways.py`). Other providers (for example MoneyUnify, Bila, Flutterwave) can be added the same way.

## Step 3: Sandbox
1. Online payments > Setup: Provider keys are for **Sandbox**, paste the API key (and callback secret if Lipila gave one).
2. Mode **Live** (this just means "use the provider"; with sandbox keys no real money moves). Save.
3. Make a payment as a parent using Lipila's sandbox test numbers. Watch it appear under Online payments, then on the invoice.
4. Optional: fill in "This system's public website address" (needs a public https address, so on a real server) so Lipila
   can notify us instantly. Without it, payments are confirmed by polling within about a minute.

## Step 4: Go live
1. Get Lipila's live keys, change "Keys are for" to **Live**, paste the live API key.
2. Start with a small real payment (a few kwacha) on a real invoice. Confirm: the money appears in Lipila, the payment appears
   on the invoice, the parent gets a WhatsApp receipt.
3. Tell parents. Keep the manual "how to pay" instructions (School settings) for those who cannot use mobile money.

## Reconciliation (monthly)
Export CSV from Online payments and compare with Lipila's statement. Every successful row has Lipila's reference and
"Recorded as payment: yes". Rows marked Overpaid need a refund or a credit decision. To reverse a payment (a refund):
refund through Lipila, then void the payment on the invoice with the reason (voided payments stay on record).

## Not included yet
Automatic refunds, a processing-fee surcharge for parents, instalment plans, receipts as PDF, and other providers.
Parents who leave the card page are not brought back automatically by every provider; the payment is still recorded when confirmed.
