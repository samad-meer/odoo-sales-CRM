from odoo.http import request

from odoo.addons.mail.controllers.google_translate import GoogleTranslateController
from odoo.addons.mail.tools.discuss import mail_route


class MailTranslateController(GoogleTranslateController):

    @mail_route("/mail/message/translate", type="jsonrpc", auth="public")
    def translate(self, message_id):
        """The chatter's Translate, by the translation service when one is set up.
        Only the company's users can use it: visitors and portal users keep Odoo's own."""
        translator = request.env['mail.translator']
        if not (request.env.user._is_internal() and translator._is_enabled()):
            return super().translate(message_id)
        message = request.env['mail.message'].search([('id', '=', message_id)])
        if not message:
            raise request.not_found()
        return translator._translate_message(message, request.env.user.lang or 'en_US')
