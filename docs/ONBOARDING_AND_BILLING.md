# Selling and collecting: onboarding strategy and school subscriptions

This is the commercial plan that the software now supports. Figures marked PROPOSED need your decision before you publish them.

## 1. What a school pays, and why
| Band | Active pupils | Per term (K) | Notes |
|---|---|---|---|
| Starter | up to 300 | 3,500 (PROPOSED) | Your entry price |
| Growth | 301 to 800 | 6,500 (PROPOSED) | Most schools |
| Large | 801 and above | 10,000 (PROPOSED) | Plus custom onboarding |
| Setup | once | 2,000 (PROPOSED) | Covers data load and training |

Reasoning: a school of 300 pupils pays about K11.67 per pupil per term. Compare that in the same currency with what other systems charge in Zambia; published figures we found were roughly $1–5 per pupil per month, but they vary and are not verified. Check current rates before quoting.

Price is set per school, not per pupil, so a school is never surprised by a bill that grows with every new student mid-term. The band is counted when the invoice is made.

## 2. Access rules (already built and tested)
- First 30 days: free trial, full access.
- After a term ends unpaid: 7 days of grace, system still works, with a warning on the Billing screen.
- After grace: SUSPENDED. The school can sign in, read every record, see its bill, and change its password. It cannot add or change data (the API returns "subscription_required"). Nothing is deleted.
- Paying a term extends access by 90 days from the later of today or the current end date.

## 3. How money reaches the platform
The school is shown the platform's details on its Billing screen and quotes the invoice number (SUB-…) as the reference.

| Route | Status today | How it is recorded |
|---|---|---|
| MTN MoMo to the platform's number | Accepted | Platform admin checks the MTN statement, then records the payment by reference |
| Bank transfer to the platform's ZMW account | Accepted | Admin checks the bank statement, then records the payment |
| Card (Stripe, PayPal) | Not recommended for Zambia | Only if the platform's legal entity can receive it; we found Zambian business accounts are restricted |
| Automatic MTN collection | Next build | Needs the platform's own MTN MoMo developer account, then the same code used for parent payments |

Recording a payment is done on the server by the platform admin:

    & $py manage.py issue_subscription_invoice --slug st-marys --kind SETUP
    & $py manage.py issue_subscription_invoice --slug st-marys --kind TERM --label "Term 1 2027"
    & $py manage.py record_subscription_payment --slug st-marys --invoice SUB-2027-0002 --amount 6500 --method MOMO --reference MP270115.1234.A56789
    & $py manage.py subscription_report

Rules built in: an invoice can only be paid once; the same reference cannot be recorded twice; the amount must match exactly.

Set the platform's receiving details in the server's environment file (never in code): PLATFORM_MOMO_NUMBER, PLATFORM_MOMO_NAME, PLATFORM_BANK_NAME, PLATFORM_BANK_ACCOUNT_NAME, PLATFORM_BANK_ACCOUNT_NO, PLATFORM_BANK_BRANCH.

## 4. Before taking real money (checklist)
1. Register the business and open a ZMW bank account in its name.
2. Open a MTN MoMo business account (the collections number schools will pay).
3. Get a company tax number, and check with an accountant how subscription income is taxed and invoiced (VAT registration thresholds apply).
4. Write the terms of service and a data processing agreement. Children's data is involved, so have a lawyer review it, and check Zambia's current data protection law.
5. Publish the price list only after items 1 to 4 and a decision on the PROPOSED figures.

## 5. Onboarding plan, week by week
- **Week 0, lead:** demo booked. Bring a sample report card, the fee schedule and a student list.
- **Week 1, set up:** create the school with `create_school`, load terms, classes, subjects, grading scale and fee items. Issue the SETUP invoice.
- **Week 2, import and train:** bulk import students and guardians, check the parent logins, train the bursar, teachers and headmaster in test mode.
- **Week 3, pilot:** run one real term alongside the old process. Compare results and fee totals. Issue the TERM invoice when the school is ready for live use.
- **Week 4 and after:** go live, review the first results cycle, first invoice run and first fee reminder. Record the first real payment.

## 6. Revenue collection routine (monthly, platform admin)
1. Run `subscription_report`. Note any school in GRACE or SUSPENDED.
2. Check the MTN and bank statements for payments with the SUB- number in their reference.
3. Record each one. Anything without a reference goes to the school's contact; never guess which school paid.
4. Send reminders by WhatsApp or email before grace ends. Give notice before suspending a school for non-payment.
5. Keep a record of every reminder and every suspension. It protects you and the school.

## 7. Packaging for growth (later)
Annual prepay at a discount, a multi-campus option, and add-on modules (attendance, payroll, admissions) once they are built. Do not promise these until they are.

## 8. Reference samples reviewed
We reviewed the public positioning of MTN Zambia's school management offer, Ontech's school system and SchoolMaster Zambia. Their pages were not available to open in this environment, so no wording or pricing has been copied from them; the landing page is original. Recheck their live pages before the launch to position against them honestly.
