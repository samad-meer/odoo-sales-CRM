from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class SaleFlowTeamRole(models.Model):
    _name = 'sale.flow.team.role'
    _description = "Sales Team Person per Role"
    _order = 'team_id, role_id'

    team_id = fields.Many2one('crm.team', required=True, ondelete='cascade', index=True)
    role_id = fields.Many2one('sale.flow.role', string="Role", required=True, ondelete='cascade')
    role_group_id = fields.Many2one(related='role_id.group_id')
    user_id = fields.Many2one(
        'res.users', string="Person", required=True, ondelete='cascade',
        domain="[('all_group_ids', 'in', role_group_id)]",
    )

    _team_role_uniq = models.Constraint(
        'UNIQUE(team_id, role_id)', "A sales team has one person per role.",
    )

    @api.constrains('user_id', 'role_id')
    def _check_user_has_role(self):
        for line in self:
            if line.role_id.group_id not in line.user_id.all_group_ids:
                raise ValidationError(_(
                    "%(user)s doesn't have the role %(role)s.", user=line.user_id.name, role=line.role_id.name,
                ))
