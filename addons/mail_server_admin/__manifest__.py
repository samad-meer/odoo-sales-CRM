{
    'name': 'Mail Server Administration',
    'version': '20.0.2.4.0',
    'category': 'Hidden/Tools',
    'summary': "The administrator connects each user's mailbox and chooses which Microsoft accounts can sign in",
    'description': """
Mail servers set up by the administrator.

On a user's form, in the Preferences tab, the administrator chooses the user's
Outgoing Mail Server (Outlook or Gmail), as the user does in their own preferences:
the user's emails are then sent from the user's own mailbox. Connecting it opens the
provider's sign-in, where the user's own account is entered, by the user or by the
administrator.

Settings > General Settings > Emails gets the Outlook app's Tenant, beside its ID and
Secret: which Microsoft accounts can sign in. common: work and personal accounts;
organizations: work and school accounts; consumers: personal accounts (Outlook.com,
Hotmail); or one organization's tenant ID or domain, for an app made for that
organization only.

Mail servers of other providers, with a username and password, are added under
Settings > Technical > Outgoing Email Servers, with the user's address as their From
filter.
""",
    'author': 'Samad',
    'license': 'LGPL-3',
    'depends': ['mail', 'microsoft_outlook'],
    'data': [
        'views/res_config_settings_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'mail_server_admin/static/src/**/*',
        ],
    },
    'installable': True,
    'application': False,
}
