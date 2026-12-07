from odoo import SUPERUSER_ID, api

OLD_RFQ_DESCRIPTION = "The customer asks for a quotation. The salesperson creates it from the email."
RFQ_DESCRIPTION = {
    'en_US': "The customer asks for a quotation. It becomes an opportunity for the salesperson, "
             "who makes the quotation from it.",
    'ar_001': "يطلب العميل عرض سعر. تصبح الرسالة فرصة للمندوب، الذي يُعدّ عرض السعر منها.",
}


def migrate(cr, version):
    """Databases from before the opportunities: the CRM stages of the Sedres process, the
    steps that move opportunities, and an opportunity for each open RFQ email still
    waiting for its quotation."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['crm.stage']._sedres_setup_stages()
    rfq = env.ref('sedres_sales.email_type_rfq', raise_if_not_found=False)
    if rfq and rfq.with_context(lang='en_US').description == OLD_RFQ_DESCRIPTION:
        installed = dict(env['res.lang'].get_installed())
        rfq.update_field_translations(
            'description', {lang: text for lang, text in RFQ_DESCRIPTION.items() if lang in installed},
        )
    emails = env['sedres.email'].search([('state', '=', 'open'), ('lead_id', '=', False), ('order_id', '=', False)])
    emails._sedres_needs_opportunity()._sedres_create_opportunity()
