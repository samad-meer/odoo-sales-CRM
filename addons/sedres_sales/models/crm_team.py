from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class CrmTeam(models.Model):
    _inherit = 'crm.team'

    sedres_flow_id = fields.Many2one(
        'sedres.flow', string="Sales Flow", index='btree_not_null',
        help="The steps this team's quotations go through. Without a flow, quotations are "
             "confirmed as usual.",
    )
    sedres_role_user_ids = fields.One2many(
        'sedres.team.role', 'team_id', string="People per Role",
        help="Who does each role's steps for this team's quotations.",
    )
    # A second alias, besides the CRM one (which creates leads): emails to it become
    # this team's customer emails.
    sedres_email_alias_id = fields.Many2one('mail.alias', string="Customer Emails Alias", copy=False, readonly=True)
    sedres_email_alias_name = fields.Char(
        string="Customer Emails Address", compute='_compute_sedres_email_alias_name',
        inverse='_inverse_sedres_email_alias_name',
        help="Emails to this address become the team's customer emails: sorted by type and "
             "given to the person who handles them.",
    )
    sedres_email_alias_domain = fields.Char(related='sedres_email_alias_id.alias_domain_id.name', string="Domain")
    sedres_email_role_id = fields.Many2one(
        'sedres.role', string="Unsorted Emails Go To", ondelete='set null',
        default=lambda self: self.env.ref('sedres_sales.role_sales_admin', raise_if_not_found=False),
        help="Customer emails that no type's rule matches, and those whose customer has no "
             "salesperson when their type has no role, go to the team's person for this role "
             "(the Sales Admin when empty).",
    )

    def _sedres_role_user(self, role):
        self.ensure_one()
        return self.sedres_role_user_ids.filtered(lambda line: line.role_id == role)[:1].user_id

    @api.depends('sedres_email_alias_id.alias_name')
    def _compute_sedres_email_alias_name(self):
        for team in self:
            team.sedres_email_alias_name = team.sedres_email_alias_id.alias_name

    def _inverse_sedres_email_alias_name(self):
        Alias = self.env['mail.alias'].sudo()
        for team in self:
            name = Alias._sanitize_alias_name(team.sedres_email_alias_name) if team.sedres_email_alias_name else False
            if team.sedres_email_alias_id:
                team.sedres_email_alias_id.sudo().alias_name = name
            elif name:
                team.sudo().sedres_email_alias_id = Alias.create({
                    'alias_name': name,
                    'alias_model_id': self.env['ir.model']._get_id('sedres.email'),
                    'alias_defaults': repr({'team_id': team.id}),
                    'alias_parent_model_id': self.env['ir.model']._get_id('crm.team'),
                    'alias_parent_thread_id': team.id,
                    'alias_domain_id': (team.company_id.alias_domain_id or self.env.company.alias_domain_id).id,
                    'alias_contact': 'everyone',
                })

    def unlink(self):
        aliases = self.sedres_email_alias_id
        result = super().unlink()
        aliases.sudo().unlink()
        return result


class SedresTeamRole(models.Model):
    _name = 'sedres.team.role'
    _description = "Sales Team Person per Role"
    _order = 'team_id, role_id'

    team_id = fields.Many2one('crm.team', required=True, ondelete='cascade', index=True)
    role_id = fields.Many2one('sedres.role', string="Role", required=True, ondelete='cascade')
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
