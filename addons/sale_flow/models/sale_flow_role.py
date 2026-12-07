from odoo import _, api, fields, models


class SaleFlowRole(models.Model):
    """A sales role (Sales Representative, Sales Admin...). Each role is backed by its
    own access group, created with it: the role's users are the group's users, and
    the access rights and menus given to the role apply to them through Odoo's usual
    security."""
    _name = 'sale.flow.role'
    _description = "Sales Role"
    _order = 'sequence, id'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    description = fields.Text(translate=True, help="What people with this role do.")
    group_id = fields.Many2one(
        'res.groups', string="Access Group", required=True, readonly=True, copy=False,
        ondelete='restrict', index=True,
        help="Created with the role. Holds its users, access rights and menus.",
    )
    user_ids = fields.Many2many(
        'res.users', related='group_id.user_ids', readonly=False, string="Users",
        domain=[('share', '=', False)],
    )
    implied_ids = fields.Many2many(
        'res.groups', related='group_id.implied_ids', readonly=False, string="Access Rights",
        help="The role's users also get these access rights, e.g. Sales / User: All Documents.",
    )
    menu_ids = fields.Many2many(
        'ir.ui.menu', related='group_id.menu_access', readonly=False, string="Menus",
        help="Menus shown only to some roles.",
    )
    access_ids = fields.One2many(
        'ir.access', related='group_id.access_ids', readonly=False, string="Model Access",
    )
    user_count = fields.Integer(compute='_compute_user_count', string="Users Count")

    @api.depends('user_ids')
    def _compute_user_count(self):
        for role in self:
            role.user_count = len(role.user_ids)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('group_id'):
                vals['group_id'] = self.env['res.groups'].create({
                    'name': vals.get('name') or _("Sales Role"),
                    'comment': _("Access group of a sales role (Sales > Configuration > Sales Roles)."),
                }).id
        return super().create(vals_list)

    def write(self, vals):
        result = super().write(vals)
        if 'name' in vals:
            for role in self:
                role.group_id.name = role.name
        return result

    def unlink(self):
        groups = self.group_id
        result = super().unlink()
        groups.unlink()
        return result

    def _sale_flow_user(self, team=None):
        """The person who does this role's steps: the one set on the sales team, or
        the role's only user."""
        self.ensure_one()
        user = team._sale_flow_role_user(self) if team else self.env['res.users']
        if not user:
            users = self.sudo().user_ids.filtered('active')
            user = users if len(users) == 1 else self.env['res.users']
        return user
