from odoo import api, fields, models
from odoo.exceptions import UserError

TRANSLATION_FIELDS = ('translation_lang', 'translation_source_lang', 'translated_subject', 'translated_body')


class MailTranslationMixin(models.AbstractModel):
    """Translate on a record that holds an email: its subject and body, in the
    reader's language, kept on the record until the email changes.

    A model using it names its subject and body fields in _translation_subject_field
    and _translation_body_field, and shows action_translate and the translated fields
    in its form."""
    _name = 'mail.translation.mixin'
    _description = "Translatable Email"
    _translation_subject_field = 'subject'
    _translation_body_field = 'body'

    translation_enabled = fields.Boolean(compute='_compute_translation_enabled')
    translation_lang = fields.Char("Translated Into", readonly=True, copy=False)
    translation_source_lang = fields.Char("Translated From", readonly=True, copy=False)
    translated_subject = fields.Char("Translated Subject", readonly=True, copy=False)
    translated_body = fields.Html("Translation", readonly=True, copy=False, sanitize_style=True)
    translation_info = fields.Char(compute='_compute_translation_info')

    def _compute_translation_enabled(self):
        enabled = self.env.user._is_internal() and self.env['mail.translator']._is_enabled()
        self.translation_enabled = enabled

    @api.depends('translation_lang', 'translation_source_lang')
    @api.depends_context('lang')
    def _compute_translation_info(self):
        translator = self.env['mail.translator']
        in_lang = self.env.lang or 'en'
        for record in self:
            if record.translation_lang and record.translation_source_lang:
                record.translation_info = self.env._(
                    "Translated from %(source_language)s into %(target_language)s.",
                    source_language=translator._language_name(record.translation_source_lang, in_lang),
                    target_language=translator._language_name(record.translation_lang, in_lang))
            else:
                record.translation_info = False

    def write(self, vals):
        # A changed email loses its translation.
        changed = {self._translation_subject_field, self._translation_body_field} & set(vals)
        if changed and not set(TRANSLATION_FIELDS) & set(vals):
            vals = dict(vals, **dict.fromkeys(TRANSLATION_FIELDS, False))
        return super().write(vals)

    def action_translate(self):
        """Translate the email into the user's language and keep it on the record."""
        self.ensure_one()
        self.check_access('read')
        lang_code = self.env.user.lang or 'en_US'
        if self.translation_lang == lang_code and self.translated_body:
            return True
        translator = self.env['mail.translator']
        result = translator._translate(
            self[self._translation_subject_field], self[self._translation_body_field], lang_code, drop_quotes=True)
        if result['unchanged']:
            raise UserError(self.env._("This email is already in %(language)s.",
                                       language=translator._language_name(result['source_lang'], self.env.lang or 'en')))
        body = result['body']
        if result['quotes_dropped']:
            body += translator._quotes_note(lang_code)
        # sudo: the translation is written for whoever can read the email
        self.sudo().write({
            'translation_lang': lang_code,
            'translation_source_lang': result['source_lang'],
            'translated_subject': result['subject'],
            'translated_body': body,
        })
        return True
