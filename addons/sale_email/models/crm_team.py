from odoo import api, fields, models


class CrmTeam(models.Model):
    _inherit = 'crm.team'

    # A second alias, besides the CRM one (which creates leads): emails to it become
    # this team's customer emails.
    sale_email_alias_id = fields.Many2one('mail.alias', string="Customer Emails Alias", copy=False, readonly=True)
    sale_email_alias_name = fields.Char(
        string="Customer Emails Address", compute='_compute_sale_email_alias_name',
        inverse='_inverse_sale_email_alias_name',
        help="Emails to this address become the team's customer emails: sorted by type and "
             "given to the person who handles them.",
    )
    sale_email_alias_domain = fields.Char(related='sale_email_alias_id.alias_domain_id.name', string="Domain")
    sale_email_role_id = fields.Many2one(
        'sale.flow.role', string="Unsorted Emails Go To", ondelete='set null',
        default=lambda self: self.env.ref('sale_flow.role_sales_admin', raise_if_not_found=False),
        help="Customer emails that no type's rule matches, and those whose customer has no "
             "salesperson when their type has no role, go to the team's person for this role "
             "(the Sales Admin when empty).",
    )

    @api.depends('sale_email_alias_id.alias_name')
    def _compute_sale_email_alias_name(self):
        for team in self:
            team.sale_email_alias_name = team.sale_email_alias_id.alias_name

    def _inverse_sale_email_alias_name(self):
        Alias = self.env['mail.alias'].sudo()
        for team in self:
            name = Alias._sanitize_alias_name(team.sale_email_alias_name) if team.sale_email_alias_name else False
            if team.sale_email_alias_id:
                team.sale_email_alias_id.sudo().alias_name = name
            elif name:
                team.sudo().sale_email_alias_id = Alias.create({
                    'alias_name': name,
                    'alias_model_id': self.env['ir.model']._get_id('sale.email'),
                    'alias_defaults': repr({'team_id': team.id}),
                    'alias_parent_model_id': self.env['ir.model']._get_id('crm.team'),
                    'alias_parent_thread_id': team.id,
                    'alias_domain_id': (team.company_id.alias_domain_id or self.env.company.alias_domain_id).id,
                    'alias_contact': 'everyone',
                })

    def unlink(self):
        aliases = self.sale_email_alias_id
        result = super().unlink()
        aliases.sudo().unlink()
        return result
