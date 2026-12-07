from odoo import SUPERUSER_ID, api

# The starting flow's steps on the Sales Dashboard: (process, approval).
STEPS = {
    'step_codes': ('rfq', False),
    'step_pricing': ('rfq', False),
    'step_price_approval': ('rfq', True),
    'step_rep_check': ('rfq', False),
    'step_ready': ('rfq', False),
    'step_sent': ('rfq', False),
    'step_po_check': ('po', False),
    'step_po_clarify': ('po', False),
    'step_go': ('po', False),
    'step_so_approval': ('po', True),
}
OLD_CN_DESCRIPTION = "Asks for a credit note on an invoice. Choose who issues it."
CN_DESCRIPTION = {
    'en_US': "Asks the approver (the Sales Manager) for a credit note on an invoice. They get "
             "an activity to approve it.",
    'ar_001': "يطلب من المعتمِد (مدير المبيعات) إشعارًا دائنًا على فاتورة. ويصله نشاط لاعتماده.",
}
CN_ACTIVITY = {'en_US': "Approve the credit note", 'ar_001': "اعتماد الإشعار الدائن"}
# The request now asks the approver to approve, not to issue.
CN_BODY = {
    'en_US': ("Please issue a credit note on invoice", "Please approve a credit note on invoice"),
    'ar_001': ("نرجو إصدار إشعار دائن على الفاتورة", "نرجو اعتماد إشعار دائن على الفاتورة"),
}
# Not sales emails any more: announcements go to the Sales Announcements channel, and
# personnel matters stay outside the sales workflow.
RETIRED = [
    'email_type_out_personnel', 'email_type_out_announcement',
    'mail_template_personnel', 'mail_template_announcement',
]


def migrate(cr, version):
    """Databases from before the Sales Dashboard and the credit note approver: what the
    module's starting data now says, where it hasn't been changed in the database."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    installed = dict(env['res.lang'].get_installed())

    def translations(texts):
        return {lang: text for lang, text in texts.items() if lang in installed}

    for xmlid, (process, approval) in STEPS.items():
        step = env.ref(f'sedres_sales.{xmlid}', raise_if_not_found=False)
        if step and not step.process:
            step.write({'process': process, 'is_approval': approval})

    for xmlid in RETIRED:
        record = env.ref(f'sedres_sales.{xmlid}', raise_if_not_found=False)
        if record:
            record.active = False

    cn = env.ref('sedres_sales.email_type_out_cn_request', raise_if_not_found=False)
    if cn:
        if not cn.recipient_role_ids:
            cn.recipient_role_ids = env.ref('sedres_sales.role_sales_manager')
        if not cn.activity_summary:
            cn.update_field_translations('activity_summary', translations(CN_ACTIVITY))
        if cn.with_context(lang='en_US').description == OLD_CN_DESCRIPTION:
            cn.update_field_translations('description', translations(CN_DESCRIPTION))
    template = env.ref('sedres_sales.mail_template_cn_request', raise_if_not_found=False)
    if template:
        bodies = {}
        for lang, (old, new) in CN_BODY.items():
            body = template.with_context(lang=lang).body_html or ''
            if lang in installed and old in body:
                bodies[lang] = body.replace(old, new)
        if bodies:
            template.update_field_translations('body_html', bodies)
