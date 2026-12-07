from odoo import fields, models


class AccountMove(models.Model):
    _inherit = 'account.move'

    sale_email_count = fields.Integer(
        compute='_compute_sale_email_count', string="Customer Emails", groups='sales_team.group_sale_salesman',
    )

    def _compute_sale_email_count(self):
        counts = dict(self.env['sale.email']._read_group(
            [('invoice_id', 'in', self.ids)], ['invoice_id'], ['__count'],
        ))
        for move in self:
            move.sale_email_count = counts.get(move, 0)

    def action_view_sale_emails(self):
        self.ensure_one()
        return self.env['sale.email']._sale_email_view_action([('invoice_id', '=', self.id)], {
            'default_invoice_id': self.id, 'default_partner_id': self.partner_id.id,
        })

    def action_send_sale_email(self):
        return self.env['sale.email.send']._sale_email_open_action(self)
