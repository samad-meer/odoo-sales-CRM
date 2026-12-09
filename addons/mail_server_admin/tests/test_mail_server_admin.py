from unittest.mock import patch

import polib

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import HttpCase, TransactionCase, new_test_user, tagged
from odoo.tools.misc import file_path
from odoo.tools.translate import TranslationModuleReader

ENDPOINT_PARAMETER = 'microsoft_outlook.endpoint'
COMMON = 'https://login.microsoftonline.com/common/oauth2/v2.0/'
CONSUMERS = 'https://login.microsoftonline.com/consumers/oauth2/v2.0/'
TENANT_ID = '0b1c2d3e-4f50-6172-8394-a5b6c7d8e9f0'


def setup_mail_server_settings(env):
    ICP = env['ir.config_parameter'].sudo()
    ICP.set_bool('base_setup.default_external_email_server', True)
    ICP.set_str('microsoft_outlook_client_id', 'test-client-id')
    ICP.set_str('microsoft_outlook_client_secret', 'test-client-secret')


@tagged('post_install', '-at_install')
class TestMailServerAdmin(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        setup_mail_server_settings(cls.env)
        cls.admin = new_test_user(
            cls.env, 'mail_server_admin', groups='base.group_user,base.group_system',
            email='admin@mail-server.example')
        cls.salesperson = new_test_user(
            cls.env, 'mail_server_salesperson', groups='base.group_user',
            email='sales.person@mail-server.example')
        cls.colleague = new_test_user(
            cls.env, 'mail_server_colleague', groups='base.group_user',
            email='colleague@mail-server.example')

    def _save_tenant(self, tenant):
        self.env['res.config.settings'].create({'microsoft_outlook_tenant': tenant}).execute()

    def _shown_tenant(self):
        return self.env['res.config.settings'].create({}).microsoft_outlook_tenant

    def _endpoint(self):
        return self.env['ir.config_parameter'].sudo().get_str(ENDPOINT_PARAMETER)

    def _servers_of(self, user):
        return self.env['ir.mail_server'].with_context(active_test=False).search([('owner_user_id', '=', user.id)])

    def test_tenant_in_settings(self):
        self.assertEqual(self._shown_tenant(), 'common', "Odoo's own default")

        self._save_tenant('consumers')
        self.assertEqual(self._endpoint(), CONSUMERS)
        self.assertEqual(self._shown_tenant(), 'consumers')
        server = self.env['ir.mail_server'].create({
            'name': 'Sales mailbox',
            'smtp_host': 'smtp.outlook.com',
            'smtp_port': 587,
            'smtp_encryption': 'starttls',
            'smtp_authentication': 'outlook',
            'smtp_user': 'sales@mail-server.example',
            'from_filter': 'sales@mail-server.example',
        })
        self.assertTrue(server.microsoft_outlook_uri.startswith(CONSUMERS + 'authorize?'), server.microsoft_outlook_uri)
        self.assertIn('client_id=test-client-id', server.microsoft_outlook_uri)

        self._save_tenant(f' {TENANT_ID} ')
        self.assertEqual(self._endpoint(), f'https://login.microsoftonline.com/{TENANT_ID}/oauth2/v2.0/')
        self.assertEqual(self._shown_tenant(), TENANT_ID)

        self._save_tenant('https://login.microsoftonline.us/organizations/oauth2/v2.0')
        self.assertEqual(self._endpoint(), 'https://login.microsoftonline.us/organizations/oauth2/v2.0/',
                         "A whole endpoint is kept, with its final slash")
        self.assertEqual(self._shown_tenant(), 'https://login.microsoftonline.us/organizations/oauth2/v2.0/')

        for tenant in ('common', '', False):
            with self.subTest(tenant=tenant):
                self._save_tenant('organizations')
                self._save_tenant(tenant)
                self.assertFalse(self._endpoint())
                self.assertEqual(self.env['ir.mail_server']._get_microsoft_endpoint(), COMMON)
                self.assertEqual(self._shown_tenant(), 'common')

    def test_wrong_tenant(self):
        self._save_tenant('consumers')
        for tenant in ('my tenant', 'tenant/../x', '-x'):
            with self.subTest(tenant=tenant), self.assertRaises(ValidationError):
                self._save_tenant(tenant)
        self.assertEqual(self._endpoint(), CONSUMERS)

    def test_administrator_sets_up_a_users_outlook(self):
        Users = self.env['res.users'].with_user(self.admin).with_context(mail_server_user_id=self.salesperson.id)
        action = Users.action_setup_outgoing_mail_server('outlook')
        self.assertEqual(action['type'], 'ir.actions.act_url')
        self.assertTrue(action['url'].startswith(COMMON + 'authorize?'), action['url'])
        self.assertIn('client_id=test-client-id', action['url'])

        server = self._servers_of(self.salesperson)
        self.assertEqual(len(server), 1)
        self.assertEqual(server.smtp_authentication, 'outlook')
        self.assertEqual(server.smtp_user, 'sales.person@mail-server.example')
        self.assertEqual(server.from_filter, 'sales.person@mail-server.example')
        self.assertFalse(server.active, "Active once the salesperson's account is signed in")
        self.assertFalse(self._servers_of(self.admin), "Not the administrator's own")

        Users.action_setup_outgoing_mail_server('default')
        self.assertFalse(self._servers_of(self.salesperson), "Back to the default server")

    def test_administrator_tests_a_users_connection(self):
        server = self.env['ir.mail_server'].create({
            'name': "Salesperson's outgoing email",
            'smtp_host': 'smtp.mail-server.example',
            'smtp_port': 587,
            'smtp_encryption': 'starttls',
            'smtp_user': 'sales.person@mail-server.example',
            'smtp_pass': 'password',
            'from_filter': 'sales.person@mail-server.example',
            'owner_user_id': self.salesperson.id,
        })
        tested = []
        IrMailServer = type(self.env['ir.mail_server'])
        with patch.object(IrMailServer, 'test_smtp_connection', lambda self: tested.append(self.id)):
            Users = self.env['res.users'].with_user(self.admin)
            Users.with_context(mail_server_user_id=self.salesperson.id).action_test_outgoing_mail_server()
            self.assertEqual(tested, [server.id])
            with self.assertRaisesRegex(UserError, 'No mail server configured'):
                Users.action_test_outgoing_mail_server()

    def test_only_an_administrator_sets_up_another_users_server(self):
        Users = self.env['res.users'].with_user(self.colleague).with_context(mail_server_user_id=self.salesperson.id)
        with self.assertRaises(AccessError):
            Users.action_setup_outgoing_mail_server('outlook')
        with self.assertRaises(AccessError):
            Users.action_test_outgoing_mail_server()
        self.assertFalse(self._servers_of(self.salesperson))

    def test_users_set_up_their_own_server(self):
        for context in ({}, {'mail_server_user_id': self.salesperson.id}):
            with self.subTest(context=context):
                Users = self.env['res.users'].with_user(self.salesperson).with_context(**context)
                action = Users.action_setup_outgoing_mail_server('outlook')
                self.assertEqual(action['type'], 'ir.actions.act_url')
                self.assertEqual(self._servers_of(self.salesperson).smtp_user, 'sales.person@mail-server.example')

    def test_every_text_has_its_arabic(self):
        po = [entry for entry in polib.pofile(file_path('mail_server_admin/i18n/ar.po')) if entry.msgstr]
        translated = {entry.msgid for entry in po}
        reader = TranslationModuleReader(self.env.cr, modules=['mail_server_admin'])
        missing = sorted({
            source for module, _type, _name, _res_id, source, _value, _comments in reader
            if module == 'mail_server_admin' and source.strip() and source not in translated
        })
        self.assertFalse(missing, "Texts without Arabic: export the .pot and translate them in i18n/ar.po")


# Opens the Preferences tab of the user's form, and checks that the Outgoing Mail Server
# can be chosen there (a list with Outlook), or that it can't (its name only).
USER_FORM_JS = """
const editable = %s;
const start = Date.now();
const run = () => {
    const tab = document.querySelector('.o_notebook .nav-link[name^="preferences"]');
    const field = document.querySelector('.o_field_mail_server_configurator_selection');
    if (field) {
        const select = field.querySelector('select');
        const choices = select ? [...select.options].map((option) => option.value) : [];
        if (editable ? choices.includes('outlook') : !select) {
            console.log('test successful');
        } else {
            console.error('Outgoing Mail Server: ' + field.outerHTML);
        }
        return;
    }
    if (tab && !tab.classList.contains('active')) {
        tab.click();
    }
    if (Date.now() - start > 45000) {
        console.error('No Outgoing Mail Server on the form');
    } else {
        setTimeout(run, 250);
    }
};
run();
"""


@tagged('post_install', '-at_install')
class TestMailServerAdminUi(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        setup_mail_server_settings(cls.env)
        cls.admin = new_test_user(
            cls.env, 'mail_server_admin', groups='base.group_user,base.group_system',
            email='admin@mail-server.example')
        cls.salesperson = new_test_user(
            cls.env, 'mail_server_salesperson', groups='base.group_user',
            email='sales.person@mail-server.example')

    def test_administrator_chooses_a_users_server_on_their_form(self):
        self.browser_js(
            f'/odoo/action-base.action_res_users/{self.salesperson.id}', USER_FORM_JS % 'true',
            login=self.admin.login, timeout=90,
        )
