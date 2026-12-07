from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Domain


class MailMessage(models.Model):
    _inherit = 'mail.message'

    sedres_email_type_id = fields.Many2one(
        'sedres.email.type', string="Email Type", index='btree_not_null', ondelete='set null',
        help="The type of the email we sent (Sales > Emails > Sent Emails).",
    )

    @api.model
    def search_panel_select_range(self, field_name, **kwargs):
        if field_name == 'sedres_email_type_id':
            # The mailboxes on the left of Sent Emails: the types of emails we send only.
            kwargs['comodel_domain'] = (
                Domain(kwargs.get('comodel_domain', Domain.TRUE)) & Domain('direction', '=', 'out')
            )
        return super().search_panel_select_range(field_name, **kwargs)

    def action_sedres_open_document(self):
        self.ensure_one()
        if not self.model or not self.res_id:
            raise UserError(_("This email isn't linked to a document."))
        record = self.env[self.model].browse(self.res_id).exists()
        if not record:
            raise UserError(_("The document of this email was deleted."))
        return {
            'type': 'ir.actions.act_window',
            'res_model': self.model,
            'res_id': self.res_id,
            'view_mode': 'form',
            'views': [(False, 'form')],
        }
