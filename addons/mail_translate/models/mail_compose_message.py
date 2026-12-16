from collections import Counter

from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.mail.wizard.mail_compose_message import _reopen


class MailComposeMessage(models.TransientModel):
    _inherit = 'mail.compose.message'

    translate_enabled = fields.Boolean(compute='_compute_translate_enabled')
    translate_lang = fields.Selection(
        selection='_get_translate_langs', string="Translate Into",
        compute='_compute_translate_lang', readonly=False, store=True,
        help="The language Translate writes the email in: the recipients' language, unless another is chosen.")
    translate_original_subject = fields.Char("Subject Before Translation")
    translate_original_body = fields.Html("Contents Before Translation", sanitize_style=True)

    @api.model
    def _get_translate_langs(self):
        return self.env['res.lang'].get_installed()

    @api.depends('composition_mode', 'composition_batch')
    def _compute_translate_enabled(self):
        # Only an email to one record: in a mass email, the contents hold the template's
        # placeholders, not the text that is sent.
        enabled = self.env['mail.translator']._is_enabled()
        for composer in self:
            composer.translate_enabled = (
                enabled and composer.composition_mode == 'comment' and not composer.composition_batch)

    @api.depends('partner_ids')
    def _compute_translate_lang(self):
        installed = {code for code, _name in self._get_translate_langs()}
        for composer in self:
            langs = Counter(partner.lang for partner in composer.partner_ids if partner.lang in installed)
            if langs:
                composer.translate_lang = langs.most_common(1)[0][0]
            elif not composer.translate_lang:
                composer.translate_lang = self.env.user.lang if self.env.user.lang in installed else False

    def action_translate(self):
        """Write the subject and the contents in the chosen language. What was written
        before is kept, for Undo Translation."""
        self.ensure_one()
        if not self.translate_enabled or not self.can_edit_body:
            raise UserError(self.env._("This email can't be translated here."))
        translator = self.env['mail.translator']
        result = translator._translate(self.subject, self.body, self.translate_lang)
        if result['unchanged']:
            raise UserError(self.env._("The email is already in %(language)s.",
                                       language=translator._language_name(result['source_lang'], self.env.lang or 'en')))
        values = {'body': result['body']}
        if result['subject']:
            values['subject'] = result['subject']
        if not self.translate_original_body and not self.translate_original_subject:
            values.update(translate_original_subject=self.subject, translate_original_body=self.body)
        self.write(values)
        return self._action_translate_reopen()

    def action_translate_undo(self):
        """Bring back the subject and the contents written before the first translation."""
        self.ensure_one()
        self.write({
            'subject': self.translate_original_subject,
            'body': self.translate_original_body,
            'translate_original_subject': False,
            'translate_original_body': False,
        })
        return self._action_translate_reopen()

    def _action_translate_reopen(self):
        return _reopen(self, self.id, self.model, context={**self.env.context, 'dialog_size': 'large'})
