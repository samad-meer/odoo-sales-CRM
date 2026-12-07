from odoo import Command, _, api, fields, models
from odoo.exceptions import UserError
from odoo.http import request

from .res_lang import ARABIC, ENGLISH


class ResUsers(models.Model):
    _inherit = 'res.users'

    sedres_role_ids = fields.Many2many(
        'sedres.role', string="Sales Roles",
        compute='_compute_sedres_role_ids', inverse='_inverse_sedres_role_ids',
        help="Sales roles (Sales > Configuration > Sales Roles). A person can hold several.",
    )

    @api.depends('group_ids')
    def _compute_sedres_role_ids(self):
        roles = self.env['sedres.role'].sudo().search([])
        for user in self:
            user.sedres_role_ids = roles.filtered(lambda role: role.group_id in user.group_ids)

    def _inverse_sedres_role_ids(self):
        roles = self.env['sedres.role'].sudo().search([])
        for user in self:
            add = user.sedres_role_ids.group_id - user.group_ids
            remove = (roles - user.sedres_role_ids).group_id & user.group_ids
            if add or remove:
                user.group_ids = [Command.link(group.id) for group in add] + [
                    Command.unlink(group.id) for group in remove
                ]

    def _sedres_has_role(self, roles):
        self.ensure_one()
        return bool(roles.sudo().group_id & self.all_group_ids)

    def _sedres_today(self):
        """Today where the user is: the deadline of an activity planned for them. Emails
        arrive in a scheduled job that runs in UTC, the day before Riyadh until 3 AM."""
        self.ensure_one()
        return fields.Date.context_today(self.with_context(tz=self.tz or self.env.context.get('tz')))

    @api.model
    def sedres_switch_language(self):
        """The top bar's language switch: the current user changes between English and
        Arabic. Returns the action that reloads the page in the new language."""
        user = self.env.user
        lang = ENGLISH if (user.lang or '').startswith('ar') else ARABIC
        if not self.env['res.lang']._lang_get(lang):
            raise UserError(_("This language isn't active. An administrator can activate it in "
                              "Settings > Languages."))
        user.lang = lang
        if request and request.session.uid == user.id:
            # The reloaded page picks its styles (right to left or not) from the
            # session's language: change it now, not one page later.
            request.session.context = dict(request.session.context, lang=lang)
        return {'type': 'ir.actions.client', 'tag': 'reload_context'}
