from odoo import fields, models


class CrmTeam(models.Model):
    _inherit = 'crm.team'

    sale_flow_id = fields.Many2one(
        'sale.flow', string="Sales Flow", index='btree_not_null',
        help="The steps this team's quotations go through. Without a flow, quotations are "
             "confirmed as usual.",
    )
    sale_flow_role_user_ids = fields.One2many(
        'sale.flow.team.role', 'team_id', string="People per Role",
        help="Who does each role's steps for this team's quotations.",
    )

    def _sale_flow_role_user(self, role):
        self.ensure_one()
        return self.sale_flow_role_user_ids.filtered(lambda line: line.role_id == role)[:1].user_id
