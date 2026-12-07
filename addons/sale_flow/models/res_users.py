from odoo import Command, api, fields, models


class ResUsers(models.Model):
    _inherit = 'res.users'

    sale_flow_role_ids = fields.Many2many(
        'sale.flow.role', string="Sales Roles",
        compute='_compute_sale_flow_role_ids', inverse='_inverse_sale_flow_role_ids',
        help="Sales roles (Sales > Configuration > Sales Roles). A person can hold several.",
    )

    @api.depends('group_ids')
    def _compute_sale_flow_role_ids(self):
        roles = self.env['sale.flow.role'].sudo().search([])
        for user in self:
            user.sale_flow_role_ids = roles.filtered(lambda role: role.group_id in user.group_ids)

    def _inverse_sale_flow_role_ids(self):
        roles = self.env['sale.flow.role'].sudo().search([])
        for user in self:
            add = user.sale_flow_role_ids.group_id - user.group_ids
            remove = (roles - user.sale_flow_role_ids).group_id & user.group_ids
            if add or remove:
                user.group_ids = [Command.link(group.id) for group in add] + [
                    Command.unlink(group.id) for group in remove
                ]

    def _sale_flow_has_role(self, roles):
        self.ensure_one()
        return bool(roles.sudo().group_id & self.all_group_ids)

    def _sale_flow_today(self):
        """Today where the user is: the deadline of an activity planned for them. A
        scheduled job runs in UTC, which can be the day before or after for the user."""
        self.ensure_one()
        return fields.Date.context_today(self.with_context(tz=self.tz or self.env.context.get('tz')))
