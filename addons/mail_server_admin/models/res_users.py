from odoo import _, api, models
from odoo.exceptions import AccessError, UserError


class ResUsers(models.Model):
    _inherit = 'res.users'

    # The Outgoing Mail Server field of a user's form sends the user whose form is open
    # as `mail_server_user_id` in the context (see static/src): an administrator sets up
    # and tests that user's server as the user would in their own preferences.

    @api.model
    def action_setup_outgoing_mail_server(self, server_type):
        user = self._mail_server_user()
        if user != self.env.user:
            return super(ResUsers, self.with_user(user)).action_setup_outgoing_mail_server(server_type)
        return super().action_setup_outgoing_mail_server(server_type)

    @api.model
    def action_test_outgoing_mail_server(self):
        user = self._mail_server_user()
        if user != self.env.user:
            return super(ResUsers, self.with_user(user)).action_test_outgoing_mail_server()
        return super().action_test_outgoing_mail_server()

    @api.model
    def _mail_server_user(self):
        """The user whose outgoing mail server is set up: the one whose form is open,
        otherwise the current user. Only an administrator sets up another user's."""
        user_id = self.env.context.get('mail_server_user_id')
        if not user_id or user_id == self.env.uid:
            return self.env.user
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(_("Only an administrator can set up another user's mail server."))
        user = self.browse(int(user_id)).exists()
        if not user:
            raise UserError(_("This user no longer exists."))
        return user
