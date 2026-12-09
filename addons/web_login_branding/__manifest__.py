{
    'name': 'Login Page Branding',
    'version': '20.0.2.3.0',
    'category': 'Hidden/Tools',
    'summary': "The login page in the company's logo, name, tagline and colors",
    'description': """
The login page in the company's branding.

On a wide screen, a panel in the company's colors shows its logo, name and tagline,
and its website, email and phone when they are set, beside the login form; the page
fits the window, without a scroll. On a phone, the panel is a band above the form.
The form is on a card, with a welcome title, icons in its fields, and its button and
links in the company's color. The browser tab shows the company's name.

Everything comes from the company: its logo, name, website, email and phone, and the
tagline and colors of its document layout (Settings > General Settings > Companies >
Configure Document Layout). The pages that share the login page's layout (reset
password, sign up, the two-factor code) get the same look. With the Website app, its
own login page applies.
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
