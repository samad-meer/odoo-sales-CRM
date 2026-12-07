from odoo import models


class MailComposeMessage(models.TransientModel):
    _inherit = 'mail.compose.message'

    def _sedres_email_type(self):
        """The type of the email being sent: given by Send Sales Email, or the
        outgoing type whose template is used."""
        self.ensure_one()
        EmailType = self.env['sedres.email.type']
        type_id = self.env.context.get('sedres_email_type_id')
        if type_id:
            return EmailType.browse(type_id).exists()
        if not self.template_id or not self.model:
            return EmailType
        return EmailType.search([
            ('direction', '=', 'out'), ('res_model', '=', self.model), ('template_id', '=', self.template_id.id),
        ], limit=1)

    def _action_send_mail(self, auto_commit=False):
        mails, messages = super()._action_send_mail(auto_commit=auto_commit)
        if len(self) == 1:
            email_type = self._sedres_email_type()
            if email_type:
                (messages | mails.exists().mail_message_id).sudo().sedres_email_type_id = email_type
        return mails, messages
