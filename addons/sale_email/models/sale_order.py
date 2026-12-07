from odoo import api, fields, models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    sale_email_count = fields.Integer(
        compute='_compute_sale_email_count', string="Customer Emails", groups='sales_team.group_sale_salesman',
    )

    def _compute_sale_email_count(self):
        counts = dict(self.env['sale.email']._read_group(
            [('order_id', 'in', self.ids)], ['order_id'], ['__count'],
        ))
        for order in self:
            order.sale_email_count = counts.get(order, 0)

    @api.model_create_multi
    def create(self, vals_list):
        orders = super().create(vals_list)
        orders.filtered('opportunity_id')._sale_email_from_opportunity()
        return orders

    def _sale_email_from_opportunity(self):
        """A quotation made from an opportunity: it gets the RFQ emails of the opportunity,
        with their files, and the opportunity's RFQ activity is done."""
        for order in self:
            lead = order.opportunity_id.sudo()
            emails = lead.sale_email_ids.filtered(lambda e: not e.order_id)
            for email in emails:
                email._sale_email_post_with_files(order)
            # Posted above: not logged again.
            emails.with_context(sale_email_no_assign=True, sale_email_no_log=True).write({'order_id': order.id})
            lead.activity_feedback(['sale_email.mail_act_sale_email_rfq'])

    def action_view_sale_emails(self):
        self.ensure_one()
        return self.env['sale.email']._sale_email_view_action([('order_id', '=', self.id)], {
            'default_order_id': self.id, 'default_partner_id': self.partner_id.id,
        })

    def action_send_sale_email(self):
        return self.env['sale.email.send']._sale_email_open_action(self)
