{
    'name': 'Login Page Branding',
    'version': '20.0.2.2.0',
    'category': 'Hidden/Tools',
    'summary': "The login page in the company's logo, name, tagline and colors",
    'description': """
The login page in the company's branding.

On a wide screen, a panel in the company's primary color shows the company's name
and tagline beside the login form; on a phone, a band of that color tops the form.
The form shows the company's logo, a welcome title, and its button and links in the
company's color. The browser tab shows the company's name.

Everything comes from the company: its logo and name, and the tagline and colors of
its document layout (Settings > General Settings > Companies > Configure Document
Layout). The pages that share the login page's layout (reset password, sign up, the
two-factor code) get the same look. With the Website app, its own login page applies.
""",
    'author': 'Samad',
    'license': 'LGPL-3',
    'depends': ['web'],
    'data': [
        'views/webclient_templates.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'web_login_branding/static/src/scss/login_branding.scss',
        ],
    },
    'installable': True,
    'application': False,
}
