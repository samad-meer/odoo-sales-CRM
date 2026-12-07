from odoo import fields, models


def _email_action(env, domain, context=None):
    action = env['ir.actions.act_window']._for_xml_id('sedres_sales.sedres_email_action')
    action['domain'] = domain
    action['context'] = context or {}
    return action


class ResPartner(models.Model):
    _inherit = 'res.partner'

    sedres_email_count = fields.Integer(
        compute='_compute_sedres_email_count', string="Customer Emails", groups='sales_team.group_sale_salesman',
    )

    def _compute_sedres_email_count(self):
        Email = self.env['sedres.email']
        for partner in self:
            partner.sedres_email_count = Email.search_count(
                [('partner_id', 'child_of', partner.commercial_partner_id.id)],
            ) if partner.id else 0

    def action_sedres_view_emails(self):
        self.ensure_one()
        return _email_action(
            self.env, [('partner_id', 'child_of', self.commercial_partner_id.id)],
            {'default_partner_id': self.id},
        )

    def action_sedres_send_email(self):
        return self.env['sedres.email.send']._sedres_open_action(self)


class AccountMove(models.Model):
    _inherit = 'account.move'

    sedres_email_count = fields.Integer(
        compute='_compute_sedres_email_count', string="Customer Emails", groups='sales_team.group_sale_salesman',
    )

    def _compute_sedres_email_count(self):
        counts = dict(self.env['sedres.email']._read_group(
            [('invoice_id', 'in', self.ids)], ['invoice_id'], ['__count'],
        ))
        for move in self:
            move.sedres_email_count = counts.get(move, 0)

    def action_sedres_view_emails(self):
        self.ensure_one()
        return _email_action(self.env, [('invoice_id', '=', self.id)], {
            'default_invoice_id': self.id, 'default_partner_id': self.partner_id.id,
        })

    def action_sedres_send_email(self):
        return self.env['sedres.email.send']._sedres_open_action(self)


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    sedres_email_ids = fields.One2many(
        'sedres.email', 'lead_id', string="Customer Emails", groups='sales_team.group_sale_salesman',
    )
    sedres_email_count = fields.Integer(
        compute='_compute_sedres_email_count', string="Customer Email Count",
        groups='sales_team.group_sale_salesman',
    )

    def _compute_sedres_email_count(self):
        counts = dict(self.env['sedres.email']._read_group(
            [('lead_id', 'in', self.ids)], ['lead_id'], ['__count'],
        ))
        for lead in self:
            lead.sedres_email_count = counts.get(lead, 0)

    def action_sedres_view_emails(self):
        self.ensure_one()
        return _email_action(self.env, [('lead_id', '=', self.id)], {
            'default_lead_id': self.id, 'default_partner_id': self.partner_id.id,
        })

    def write(self, vals):
        result = super().write(vals)
        if vals.get('user_id'):
            # Referred to another salesperson: the RFQ to quote goes with it.
            rfq = self.env.ref('sedres_sales.mail_act_sedres_rfq', raise_if_not_found=False)
            self.sudo().activity_ids.filtered(lambda a: a.activity_type_id == rfq).write(
                {'user_id': vals['user_id']}
            )
        return result


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    sedres_email_count = fields.Integer(
        compute='_compute_sedres_email_count', string="Customer Emails", groups='sales_team.group_sale_salesman',
    )

    def _compute_sedres_email_count(self):
        counts = dict(self.env['sedres.email']._read_group(
            [('order_id', 'in', self.ids)], ['order_id'], ['__count'],
        ))
        for order in self:
            order.sedres_email_count = counts.get(order, 0)

    def action_sedres_view_emails(self):
        self.ensure_one()
        return _email_action(self.env, [('order_id', '=', self.id)], {
            'default_order_id': self.id, 'default_partner_id': self.partner_id.id,
        })

    def action_sedres_send_email(self):
        return self.env['sedres.email.send']._sedres_open_action(self)
