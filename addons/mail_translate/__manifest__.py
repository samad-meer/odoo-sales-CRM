{
    'name': 'Email Translation',
    'version': '20.0.2.5.0',
    'category': 'Productivity/Discuss',
    'summary': "Translate emails, subject and body, keeping their meaning and tone",
    'description': """
Email translation, subject and body, by a language model of the company's choice.

The translation keeps the meaning, the tone and the courtesy of the email rather than
its words, and keeps names, codes, numbers, amounts, dates and links as they are.

- Reading: Translate on a message in the chatter shows it, subject and body, in the
  reader's language. Each message is translated once per language and kept for two
  weeks, as Odoo does with its own message translation.
- Writing: Translate in the email window turns the subject and body into the language
  chosen beside the button, by default the recipients' language. The sender reads it
  before sending; Undo Translation brings back what was written.
- Other add-ons can offer it on their own records (mail.translation.mixin).

Settings > General Settings > Discuss > Translate Emails: the translation service
(Claude, from Anthropic, or Gemini, from Google), the API key of the company's own
account with it, and the model. Test Translation checks them. The email's text is
sent to that service.

Claude needs the Python package anthropic on the server; Gemini needs nothing more.
""",
    'author': 'Samad',
    'license': 'LGPL-3',
    'depends': ['mail', 'base_setup'],
    'data': [
        'views/res_config_settings_views.xml',
        'views/mail_compose_message_views.xml',
    ],
    'installable': True,
    'application': False,
}
