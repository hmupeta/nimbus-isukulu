# Connecting Nimbus iSukulu to WhatsApp

**Read this first.** The messaging system was tested against a *simulated* WhatsApp server that checks every request,
rejects bad tokens and bad numbers, and fails once before succeeding. It has NOT been tested against Meta's real service
(that needs your Meta account). Expect your first real message to be the real test, and tell us exactly what Meta says if it
fails. Meta's screens and rules change often: where this guide and Meta's current documentation disagree, follow Meta.

## What parents receive (all optional, switchable per school)
- Results released: when the headmaster approves a class.
- Invoice issued: when the bursar generates invoices.
- Payment received: a receipt with the remaining balance.
- Fee reminder: when the bursar presses "Send fee reminders" (at most one per invoice per week).
Messages go to the primary (billing) guardian of each student, using their WhatsApp number, or their phone number if no
WhatsApp number is set. A parent with no usable number, or who is marked "opted out", is listed as Skipped with the reason.

## Step 1: Try it with no Meta account at all (Test mode)
1. Admin menu > WhatsApp > Setup > Mode: **Test** > Save.
2. Do normal work: approve results, generate invoices, record a payment, press "Send fee reminders".
3. Open WhatsApp > Messages. You will see exactly what each parent would receive. Nothing is sent anywhere.
4. Start the message sender so "Queued" becomes "Sent" (it only marks them in Test mode):
       & $py manage.py send_notifications
   Leave that window open. (On a server it runs as a service: see docs/DEPLOYMENT.md.)
Use Test mode to train staff and to check parents' numbers before going live.

## Step 2: What you need before Live mode
- A Meta (Facebook) business account and a Meta developer account.
- A phone number for the school's WhatsApp that is NOT already registered in the normal WhatsApp or WhatsApp Business
  app (a number can be moved, but then it stops working in that app). It must be able to receive a verification SMS or call.
- Time: template approval can take minutes to days, and business verification (needed for higher sending limits) can take days.
- Parents who have agreed to be contacted on WhatsApp. Collect this on the admission form. The system lets you mark a
  parent as opted out (Guardians > Edit).

## Step 3: Set up WhatsApp in Meta's dashboard (typical path)
1. developers.facebook.com > Create app > type **Business** > add the **WhatsApp** product.
2. In WhatsApp > API setup note the **Phone number ID** (digits; NOT the phone number). Meta gives you a test number first,
   which can message only a few numbers you add as recipients. Add your own phone to try it.
3. **Access token.** The one on the API setup page expires in about a day (fine for a first try). For the school create
   a permanent one: Meta Business Settings > Users > **System users** > Add > give it the app > Generate token with the
   permissions **whatsapp_business_messaging** and **whatsapp_business_management**. Copy it once.
4. **App secret**: App settings > Basic > App secret > Show. (Only needed for delivery receipts, step 6.)
5. **Templates.** WhatsApp Manager > Message templates > Create template, once for each of the four messages. The exact text,
   names and variable meanings are shown in our app under WhatsApp > Templates (with a Copy button). Category **Utility**,
   language as shown (default English, code `en`). Wait until each shows Approved.

## Step 4: Switch on Live mode
1. WhatsApp > Setup: paste the Phone number ID, Access token and App secret. Keep the template names as in Meta.
2. Mode: **Live** > Save. (Live is refused until the phone number ID and token are present.)
3. "Send a test message to": your own number > Send test message. Make sure the message sender is running. Within about
   15 seconds the message should show Sent, then Delivered/Read if delivery receipts are set up.
4. If it shows **Failed**, read the reason on the row, fix it, and press Retry.

## Step 5: The message sender must be running
Messages are queued instantly but only sent by `send_notifications`. If it is not running, messages stay Queued. A message that
fails for a temporary reason (network, WhatsApp overloaded) is retried automatically after 2 and 4 minutes, then marked Failed.
A message that cannot succeed (bad number, template not approved, bad token) is marked Failed at once.

## Step 6 (optional): Delivery receipts (Delivered / Read)
Needs a public **https** address, so this works on a real server, not on localhost.
1. In Meta: WhatsApp > Configuration > Webhook > Edit. Callback URL and Verify token are shown on our Setup tab.
2. Press Verify and save, then subscribe to the **messages** field.
Meta then reports Delivered and Read, and any delivery failure with its reason. Without this, messages stay at "Sent".

## Typical failure reasons (check Meta's error-code list for the current meaning)
| Shown on the message | Usually means |
|---|---|
| 190 / "access token is invalid or has expired" | Token expired or wrong. Create a permanent system-user token and paste it in Setup |
| 132001 | A template with that name and language is not approved in Meta. Check the names in Setup |
| 132000 | The template has a different number of variables than our message sends. Re-create it from our Templates tab |
| 131030 | Test number only: the parent's number is not on your allowed recipient list in Meta |
| 131026 | The number is not on WhatsApp, or the message could not be delivered |
| "No valid WhatsApp or phone number on file" | Fix the parent's number under Guardians |

## Costs and etiquette
Meta charges for business-initiated messages, by category and country. Check Meta's current pricing page before you go
live and estimate: students x messages per term. Only send what these templates are for (notices about results, invoices and
payments). Do not use them for general announcements or marketing. Respect opt-outs.

## Security notes
- The access token and app secret are stored encrypted. The key is SECRETS_KEY in the server's environment. **Back it
  up.** If it is lost or changed, re-enter the token and secret in Setup (nothing else is affected).
- The delivery-receipt address checks Meta's signature on every call; unsigned calls are refused.
