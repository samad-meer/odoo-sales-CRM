import json

import polib

from odoo.exceptions import UserError
from odoo.tests import HttpCase, TransactionCase, new_test_user, tagged
from odoo.tools.misc import file_path
from odoo.tools.translate import TranslationModuleReader

ENGLISH, ARABIC, FRENCH = 'en_US', 'ar_001', 'fr_FR'


def activate_languages(env, *codes):
    """Activate languages, with this add-on's translations only: quicker than the
    translations of every installed module."""
    for code in codes:
        env['res.lang']._activate_lang(code)
    env['ir.module.module'].search([('name', '=', 'web_language_switch')])._update_translations(list(codes))


# Checks the page's language (its direction and the switch's label), clicks the switch
# and, when it opens a list, the language `target`. Succeeds when the server has changed
# the language, just before the page reloads in it.
SWITCH_JS = """
const [rtl, label, target] = %s;
const origOpen = XMLHttpRequest.prototype.open;
XMLHttpRequest.prototype.open = function (method, url, ...rest) {
    if (String(url).includes("switch_language")) {
        this.addEventListener("load", () => this.status === 200
            ? console.log("test successful")
            : console.error("The language switch failed: " + this.status));
    }
    return origOpen.call(this, method, url, ...rest);
};
const start = Date.now();
let clicked = false;
let picked = false;
const run = () => {
    const button = document.querySelector(".o_language_switch");
    const now = {
        rtl: document.body.classList.contains("o_rtl"),
        label: button?.textContent.trim(),
    };
    const item = document.querySelector(`[data-language="${target}"]`);
    if (!clicked && now.rtl === rtl && now.label === label) {
        clicked = true;
        button.click();
    } else if (clicked && !picked && item) {
        picked = true;
        item.click();
    }
    if (Date.now() - start > 45000) {
        console.error("The language didn't change: " + JSON.stringify({ ...now, clicked, picked }));
    } else {
        setTimeout(run, 250);
    }
};
run();
"""


@tagged('post_install', '-at_install')
class TestLanguageSwitch(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        activate_languages(cls.env, ARABIC)
        cls.user = new_test_user(cls.env, 'language_switch_user', groups='base.group_user,base.group_partner_manager')

    def test_new_contacts_get_the_companys_language(self):
        IrDefault = self.env['ir.default']
        Lang = self.env['res.lang']
        self.assertTrue(IrDefault._get('res.partner', 'lang'), "Set when the add-on is installed")

        field = self.env['ir.model.fields']._get('res.partner', 'lang')
        IrDefault.search([('field_id', '=', field.id)]).unlink()
        company_partner = self.env.ref('base.main_company').partner_id
        company_partner.lang = ENGLISH
        Lang._language_switch_set_default()
        self.assertEqual(IrDefault._get('res.partner', 'lang'), ENGLISH)
        self.user.lang = ARABIC
        contact = self.env['res.partner'].with_user(self.user).with_context(lang=ARABIC).create({'name': 'Red Sea'})
        self.assertEqual(contact.lang, ENGLISH, "Not the language of the user who creates it")

        IrDefault.set('res.partner', 'lang', ARABIC)
        Lang._language_switch_set_default()
        self.assertEqual(IrDefault._get('res.partner', 'lang'), ARABIC, "An administrator's choice is kept")

    def test_switch_language(self):
        Users = self.env['res.users'].with_user(self.user)
        self.assertEqual(self.user.lang, ENGLISH)
        action = Users.switch_language(ARABIC)
        self.assertEqual(self.user.lang, ARABIC)
        self.assertEqual(action, {'type': 'ir.actions.client', 'tag': 'reload_context'})
        Users.switch_language(ENGLISH)
        self.assertEqual(self.user.lang, ENGLISH)

        inactive = self.env['res.lang'].with_context(active_test=False).search([('active', '=', False)], limit=1)
        for lang in (inactive.code, 'xx_XX', '', False):
            with self.subTest(lang=lang), self.assertRaises(UserError):
                Users.switch_language(lang)
        self.assertEqual(self.user.lang, ENGLISH)

    def test_languages_named_in_their_own_language(self):
        Lang = self.env['res.lang']
        choices = dict(Lang._language_switch_choices())
        self.assertEqual(set(choices), {code for code, _name in Lang.get_installed()})
        self.assertEqual(choices[ARABIC], 'الْعَرَبيّة', '"Arabic / الْعَرَبيّة" is named in Arabic')
        self.assertEqual(choices[ENGLISH], 'English', "Without the region")

        activate_languages(self.env, FRENCH, 'en_GB')
        choices = dict(Lang._language_switch_choices())
        self.assertEqual(choices[FRENCH], 'Français')
        self.assertEqual(choices[ENGLISH], 'English (US)', "With the region, to tell it from English (UK)")
        self.assertEqual(choices['en_GB'], 'English (UK)')

    def test_switch_in_arabic(self):
        translations, _lang = self.env['ir.http']._get_translations_for_webclient(['web_language_switch'], ARABIC)
        messages = {message['id']: message['string'] for message in translations['web_language_switch']['messages']}
        self.assertEqual(messages.get("Change the language"), "تغيير اللغة")
        with self.assertRaisesRegex(UserError, "هذه اللغة غير مفعّلة"):
            self.env['res.users'].with_user(self.user).with_context(lang=ARABIC).switch_language('xx_XX')

    def test_every_text_has_its_arabic(self):
        po = [entry for entry in polib.pofile(file_path('web_language_switch/i18n/ar.po')) if entry.msgstr]
        translated = {entry.msgid for entry in po}
        reader = TranslationModuleReader(self.env.cr, modules=['web_language_switch'])
        missing = sorted({
            source for module, _type, _name, _res_id, source, _value, _comments in reader
            if module == 'web_language_switch' and source.strip() and source not in translated
        })
        self.assertFalse(missing, "Texts without Arabic: export the .pot and translate them in i18n/ar.po")


@tagged('post_install', '-at_install')
class TestLanguageSwitchUi(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        activate_languages(cls.env, ARABIC)
        cls.user = new_test_user(cls.env, 'language_switch_user', groups='base.group_user')

    def _build_right_to_left_styles(self):
        # The first right-to-left page builds its styles: build them first, so the page
        # doesn't wait for them.
        for bundle in ('web.assets_web', 'web.assets_web_print'):
            self.env['ir.qweb']._get_asset_bundle(bundle, js=False, rtl=True).css()

    def _label(self, code):
        return dict(self.env['res.lang']._language_switch_choices())[code]

    def test_languages_in_the_session(self):
        self.authenticate(self.user.login, self.user.login)
        info = self.make_jsonrpc_request('/web/session/get_session_info', {})
        self.assertEqual(info['language_switch'], [list(choice) for choice in self.env['res.lang']._language_switch_choices()])
        self.assertIn([ARABIC, 'الْعَرَبيّة'], info['language_switch'])

        portal = new_test_user(self.env, 'language_switch_portal', groups='base.group_portal')
        # Their first page creates their settings: not in this read-only request.
        self.env['res.users.settings']._find_or_create_for_user(portal)
        self.authenticate(portal.login, portal.login)
        info = self.make_jsonrpc_request('/web/session/get_session_info', {})
        self.assertNotIn('language_switch', info, "The switch is for the internal users' screens")

    def test_page_after_the_switch_is_right_to_left(self):
        """The page the switch reloads already has the right-to-left styles, not only
        the next one."""
        self.authenticate(self.user.login, self.user.login)
        page = self.url_open('/odoo', timeout=120).text
        self.assertNotIn('.rtl.min.css', page)
        self.make_jsonrpc_request('/web/dataset/call_kw/res.users/switch_language', {
            'model': 'res.users', 'method': 'switch_language', 'args': [ARABIC], 'kwargs': {},
        })
        page = self.url_open('/odoo', timeout=120).text
        self.assertIn('web.assets_web.rtl.min.css', page)

    def test_one_click_with_two_languages(self):
        """With two languages the top bar shows the other one: an Arabic user sees the
        screens right to left and changes to English in one click; an English user
        changes to Arabic."""
        if {code for code, _name in self.env['res.lang'].get_installed()} != {ENGLISH, ARABIC}:
            self.skipTest("Needs English and Arabic as the only active languages")
        arabic_user = new_test_user(self.env, 'language_switch_arabic', groups='base.group_user', lang=ARABIC)
        self._build_right_to_left_styles()
        for user, rtl, label, after in [
            (arabic_user, True, "English", ENGLISH),
            (self.user, False, "الْعَرَبيّة", ARABIC),
        ]:
            with self.subTest(login=user.login):
                self.browser_js('/odoo', SWITCH_JS % json.dumps([rtl, label, after]), login=user.login, timeout=90)
                user.invalidate_recordset(['lang'])
                self.assertEqual(user.lang, after)

    def test_list_with_more_languages(self):
        """With more than two languages the top bar shows the user's language, and
        opens the list of the others."""
        activate_languages(self.env, FRENCH)
        self._build_right_to_left_styles()
        self.browser_js(
            '/odoo', SWITCH_JS % json.dumps([False, self._label(ENGLISH), ARABIC]),
            login=self.user.login, timeout=90,
        )
        self.user.invalidate_recordset(['lang'])
        self.assertEqual(self.user.lang, ARABIC)
        self.browser_js(
            '/odoo', SWITCH_JS % json.dumps([True, self._label(ARABIC), FRENCH]),
            login=self.user.login, timeout=90,
        )
        self.user.invalidate_recordset(['lang'])
        self.assertEqual(self.user.lang, FRENCH)
