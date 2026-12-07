{
    'name': 'Language Switch',
    'version': '20.0.2.0.0',
    'category': 'Hidden/Tools',
    'summary': 'Change the language in one click from the top bar',
    'description': """
A language switch in the top bar.

With two active languages, the top bar shows the other language, written in that
language: one click changes the user's language and reloads the page in it, right to
left when the language is. With more languages, the switch opens their list.

Activate the languages under Settings > Languages. New contacts get the company's
language, whatever the language of the user who creates them.
""",
    'author': 'Samad',
    'license': 'LGPL-3',
    'depends': ['web'],
    'data': [
        'data/res_lang_data.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'web_language_switch/static/src/**/*',
        ],
    },
    'installable': True,
    'application': False,
}
