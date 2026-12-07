from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    sale_email_count = fields.Integer(
        compute='_compute_sale_email_count', string="Customer Emails", groups='sales_team.group_sale_salesman',
    )

    def _compute_sale_email_count(self):
        Email = self.env['sale.email']
        for partner in self:
            partner.sale_email_count = Email.search_count(
                [('partner_id', 'child_of', partner.commercial_partner_id.id)],
            ) if partner.id else 0

    def action_view_sale_emails(self):
        self.ensure_one()
        return self.env['sale.email']._sale_email_view_action(
            [('partner_id', 'child_of', self.commercial_partner_id.id)],
            {'default_partner_id': self.id},
        )

    def action_send_sale_email(self):
        return self.env['sale.email.send']._sale_email_open_action(self)
