from odoo import fields, models


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    sale_email_ids = fields.One2many(
        'sale.email', 'lead_id', string="Customer Emails", groups='sales_team.group_sale_salesman',
    )
    sale_email_count = fields.Integer(
        compute='_compute_sale_email_count', string="Customer Email Count",
        groups='sales_team.group_sale_salesman',
    )

    def _compute_sale_email_count(self):
        counts = dict(self.env['sale.email']._read_group(
            [('lead_id', 'in', self.ids)], ['lead_id'], ['__count'],
        ))
        for lead in self:
            lead.sale_email_count = counts.get(lead, 0)

    def action_view_sale_emails(self):
        self.ensure_one()
        return self.env['sale.email']._sale_email_view_action([('lead_id', '=', self.id)], {
            'default_lead_id': self.id, 'default_partner_id': self.partner_id.id,
        })

    def write(self, vals):
        result = super().write(vals)
        if vals.get('user_id'):
            # Referred to another salesperson: the RFQ to quote goes with it.
            rfq = self.env.ref('sale_email.mail_act_sale_email_rfq', raise_if_not_found=False)
            self.sudo().activity_ids.filtered(lambda a: a.activity_type_id == rfq).write(
                {'user_id': vals['user_id']}
            )
        return result
