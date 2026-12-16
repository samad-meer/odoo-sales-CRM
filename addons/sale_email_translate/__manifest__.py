{
    'name': 'Sales Emails Translation',
    'version': '20.0.2.5.0',
    'category': 'Sales/Sales',
    'summary': "Translate customer emails, subject and body, in the Customer Emails mailbox",
    'description': """
Translate on a customer email (Sales > Customer Emails): its subject and body in the
reader's language, in the Translation tab, with the language it was translated from.
The translation stays on the email until the email changes. It uses the translation
service set up in Settings (Email Translation).

Installed by itself when both Sales Emails and Email Translation are.
""",
    'author': 'Samad',
    'license': 'LGPL-3',
    'depends': ['sale_email', 'mail_translate'],
    'data': [
        'views/sale_email_views.xml',
    ],
    'auto_install': True,
    'installable': True,
    'application': False,
}
