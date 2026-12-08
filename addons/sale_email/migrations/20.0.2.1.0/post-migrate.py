from odoo import SUPERUSER_ID, api

# The starting data is noupdate: an update leaves it as it is. What is new in this
# version is set here, on the records that are still there.
NEW_SETTINGS = {
    'sale_email.email_type_quotation_followup': 'link_opportunity',
    'sale_email.email_type_customer_info': 'keep_on_customer',
}
# The follow-up email had blanks to fill in. Its activity sends it in one click, so it
# is complete now. A wording changed by an admin has no such sentence and stays.
NEW_WORDING = {
    "I am following up on my email of [date] about [subject]. We have not received your response yet.":
        "I am following up on my earlier email, as we have not received your response yet.",
    "Could you please let us know [what we need from the customer]?":
        "Could you please get back to us at your earliest convenience? "
        "If you need any further information, I will be glad to help.",
}


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    for xmlid, field in NEW_SETTINGS.items():
        email_type = env.ref(xmlid, raise_if_not_found=False)
        if email_type:
            email_type[field] = True

    template = env.ref('sale_email.mail_template_email_followup', raise_if_not_found=False)
    if template:
        english = str(template.with_context(lang='en_US').body_html or '')
        body = english
        for old, new in NEW_WORDING.items():
            body = body.replace(old, new)
        if body != english:
            # In English only: the translations of the old wording have the blanks too, and
            # a write would carry them over to the new one. This update loads the new ones.
            cr.execute(
                "UPDATE mail_template SET body_html = jsonb_build_object('en_US', %s::text) WHERE id = %s",
                [body, template.id],
            )
            template.invalidate_recordset(['body_html'])
