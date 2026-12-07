"""Demo customer emails for a local sales_dev database: one of each common kind,
received as through the mail gateway, so they are sorted, assigned and linked.

Run once, after scripts/demo_data.py:

    python odoo-bin shell -c odoo.conf -d sales_dev --no-http < scripts/demo_emails.py

Needs sale_email. The demo customers get their salesperson (Khalid or Omar) if they
have none. For a local test database only.
"""
import sys
import uuid
from email.message import EmailMessage

sys.stdout.reconfigure(errors='replace')  # the Windows console can't print Arabic

DEMO = 'sales_demo'  # the demo records' external ids, as in scripts/demo_data.py

ref = env.ref  # noqa: F821  (env is given by odoo-bin shell)
if not ref(f'{DEMO}.rep_khalid', raise_if_not_found=False):
    raise SystemExit("Run scripts/demo_data.py first.")
if ref(f'{DEMO}.email_rfq', raise_if_not_found=False):
    raise SystemExit("Demo emails are already in this database.")

team = ref('sales_team.team_sales_department')
khalid, omar = ref(f'{DEMO}.rep_khalid'), ref(f'{DEMO}.rep_omar')


def customer(name, salesperson):
    partner = env['res.partner'].search([('name', '=', name)], limit=1)  # noqa: F821
    if not partner:
        raise SystemExit(f"Demo customer {name} not found: run scripts/demo_data.py first.")
    if not partner.user_id:
        partner.user_id = salesperson
    return partner


gulf = customer("Gulf Coatings Factory", khalid)
najd = customer("Najd Water Treatment Co.", omar)
red_sea = customer("Red Sea Cleaning Products", khalid)


def receive(name, partner, subject, body, attachment=None):
    message = EmailMessage()
    message['From'] = f'"{partner.name}" <{partner.email}>'
    message['To'] = 'sales@sales-demo.example'
    message['Subject'] = subject
    message['Message-ID'] = f'<{uuid.uuid4()}@demo.example>'
    message.set_content(body)
    if attachment:
        message.add_attachment(attachment[1], maintype='application', subtype='pdf', filename=attachment[0])
    env['mail.thread'].message_process(  # noqa: F821
        'sale.email', message.as_string(), custom_values={'team_id': team.id},
    )
    email = env['sale.email'].search([('name', '=', subject)], order='id desc', limit=1)  # noqa: F821
    env['ir.model.data'].create({  # noqa: F821
        'module': DEMO, 'name': f'email_{name}', 'model': email._name,
        'res_id': email.id, 'noupdate': True,
    })
    print(f"{subject!r}: {email.type_id.name or 'not sorted'} -> {email.user_id.name or email.role_id.name}"
          + (f" (linked to {email.order_id.name})" if email.order_id else ""))
    return email


receive('rfq', gulf, "RFQ: Sodium Hypochlorite 12% and Citric Acid",
        "Dear Sales team,\n\nPlease quote the following, delivered to our Dammam plant:\n"
        "- Sodium Hypochlorite 12%, 1000 L IBC: 6\n- Citric Acid Monohydrate, 25 kg bag: 80\n\n"
        "Best regards,\nPurchasing, Gulf Coatings Factory",
        attachment=('RFQ-GCF-91.pdf', b'%PDF-1.4 demo RFQ'))
# Arabic, written as escapes: odoo-bin shell reads the script in the console's encoding.
receive('rfq_arabic', najd, "\u0637\u0644\u0628 \u0639\u0631\u0636 \u0633\u0639\u0631 - \u0647\u064a\u062f\u0631\u0648\u0643\u0633\u064a\u062f \u0627\u0644\u0635\u0648\u062f\u064a\u0648\u0645",
        "\u0627\u0644\u0633\u0644\u0627\u0645 \u0639\u0644\u064a\u0643\u0645\u060c\n\u0646\u0631\u062c\u0648 \u062a\u0632\u0648\u064a\u062f\u0646\u0627 \u0628\u0639\u0631\u0636 \u0633\u0639\u0631 \u0644\u0639\u062f\u062f 150 \u0643\u064a\u0633 \u0635\u0648\u062f\u0627 \u0643\u0627\u0648\u064a\u0629 25 \u0643\u062c\u0645.\n\u0645\u0639 \u0627\u0644\u0634\u0643\u0631")
receive('quotation_followup', najd, "Follow up: quotation for RFQ-NWT-118",
        "Dear Omar,\nAny update on the quotation for our RFQ-NWT-118? We need it this week.\nRegards")
receive('sds', red_sea, "Please send the SDS of Glycerine 99.5%",
        "Hello,\nOur HSE department needs the Safety Data Sheet of Glycerine 99.5% USP.\nThanks")
receive('complaint', gulf, "Complaint: 2 leaking drums of Isopropyl Alcohol",
        "Dear Khalid,\nTwo drums of IPA 99% from the last delivery were leaking on arrival. "
        "Photos attached.\nPlease advise.",
        attachment=('leaking-drums.pdf', b'%PDF-1.4 demo photos'))
receive('delivery', red_sea, "Delivery status of PO-RSC-2026-311",
        "Hello,\nWhen will our PO-RSC-2026-311 be delivered to Jeddah?\nRegards")
receive('payment', najd, "Payment remittance for PO-NWT-55821",
        "Dear Sales team,\nPlease find attached the bank transfer for PO-NWT-55821.\nRegards, Accounts")
receive('customer_info', gulf, "Updated National Address and CR certificate",
        "Dear Sales team,\nAttached are our new National Address and Commercial Registration certificate.")
receive('unsorted', red_sea, "Visit next Tuesday?",
        "Hi Khalid,\nAre you available to visit us next Tuesday morning?")

env.cr.commit()  # noqa: F821
print("Demo emails created: Sales > Emails > Customer Emails.")
