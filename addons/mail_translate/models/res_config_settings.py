from odoo import api, fields, models
from odoo.tools import html2plaintext

from .mail_translator import DEFAULT_MODELS, PARAM_API_KEY, PARAM_MODEL, PARAM_PROVIDER

# What Test Translation translates, by the language it translates into.
TEST_SAMPLES = {
    'ar_001': (
        "Your quotation is ready",
        "<p>Dear customer,</p><p>Please find attached our quotation S00042 for 12 units, valid until 31/01/2027.</p>",
    ),
    'en_US': (
        "عرض السعر جاهز",
        "<p>عميلنا العزيز،</p><p>تجدون مرفقاً عرض السعر S00042 لعدد 12 وحدة، صالح حتى 31/01/2027.</p>",
    ),
}


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    mail_translate_provider = fields.Selection(
        [('anthropic', "Claude (Anthropic)"), ('google', "Gemini (Google)")],
        string="Translation Service", config_parameter=PARAM_PROVIDER,
        help="The service that translates emails. The text of an email is sent to it when someone translates it.")
    mail_translate_api_key = fields.Char(
        "Translation API Key", config_parameter=PARAM_API_KEY,
        help="The API key of the company's own account with the translation service. The account pays for the translations.")
    mail_translate_model = fields.Char(
        "Translation Model", config_parameter=PARAM_MODEL,
        help="The service's model that translates. Each service starts with one; change it to use another.")

    @api.onchange('mail_translate_provider')
    def _onchange_mail_translate_provider(self):
        """A model of the other service, or none, gives way to this service's own."""
        if not self.mail_translate_provider:
            return
        if not self.mail_translate_model or self.mail_translate_model in DEFAULT_MODELS.values():
            self.mail_translate_model = DEFAULT_MODELS[self.mail_translate_provider]

    def action_mail_translate_test(self):
        """Translate a sample with the service, key and model on the screen, saved or not:
        into Arabic, or into English for an Arabic user."""
        self.ensure_one()
        lang_code = 'en_US' if (self.env.user.lang or '').startswith('ar') else 'ar_001'
        sample_subject, sample_body = TEST_SAMPLES[lang_code]
        result = self.env['mail.translator']._translate(sample_subject, sample_body, lang_code, config={
            'provider': self.mail_translate_provider,
            'api_key': self.mail_translate_api_key,
            'model': self.mail_translate_model,
        })
        translation = "%s\n\n%s" % (result['subject'], html2plaintext(result['body']))
        title = self.env._("The translation works")
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {'type': 'success', 'title': title, 'message': translation, 'sticky': True},
        }
