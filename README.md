# Sales Flows and Sales Emails (Odoo 20)

Seven Odoo 20 add-ons for a sales department, on top of Odoo Sales and CRM. Nothing
in them is specific to one company: the process, the roles, the email types, the
templates and the branding are records in the database, so each customer's
administrator sets up their own from the screens, without code.

| Add-on | What it adds | Needs |
|---|---|---|
| `sale_flow` (Sales Flows) | Quotation steps with roles, price and order approvals, Waiting for Me, the Sales Dashboard | `sale_management`, `sale_crm`, `board` |
| `sale_email` (Sales Emails) | Customer emails sorted by type into mailboxes; sales emails sent by type from templates | `sale_flow` |
| `web_language_switch` (Language Switch) | The language in one click from the top bar | `web` only: works without the others |
| `web_login_branding` (Login Page Branding) | The login page in the company's logo, name, tagline and colors | `web` only: works without the others |
| `mail_server_admin` (Mail Server Administration) | The administrator connects each user's mailbox from the user's form; the Outlook app's tenant in Settings | `mail`, `microsoft_outlook`: works without the others |
| `mail_translate` (Email Translation) | Emails translated, subject and body, keeping their meaning and tone: on each message in the chatter, and in the email window before sending | `mail`: works without the others |
| `sale_email_translate` (Sales Emails Translation) | Translate on a customer email, in the Customer Emails mailbox | `sale_email`, `mail_translate`: installed by itself with both |

On install, `sale_flow` sets up a starting flow, from the customer's request for
quotation (RFQ) to the approved sales order, with four roles. `sale_email` sets up
12 customer email types and 18 outgoing email types of a trading company. They are
starting data: change them, or replace them, under **Sales → Configuration → Sales
Flows and Roles**.

## Versions

- **2.5** adds `mail_translate` and `sale_email_translate`: an email translated
  into the reader's language, subject and body, keeping its meaning and tone rather
  than its words, by a language model the company chooses in Settings.
- **2.4.1** shows each user's Sales Roles in the users list (Settings → Users),
  beside Odoo's own Role (Light, User, Administrator), which is their level of
  access.
- **2.4** adds `mail_server_admin`: an administrator connects a salesperson's
  Outlook or Gmail mailbox from the salesperson's user form, and sets which
  Microsoft accounts can sign in (the Outlook app's tenant) in Settings.
- **2.3** redesigns the login page: the logo, the company's website, email and
  phone on the brand panel, the form on a card, and a page that fits the window
  without a scroll.
- **2.2** adds `web_login_branding`: the login page in the company's branding.
- **2.1** logs a customer's follow-up for a quotation on their open opportunity,
  keeps the documents a customer sends about their company on the customer's
  record, and schedules Follow-up on Email Response and Follow-up on Collection as
  activities.
- **2.0** splits the work into the three add-ons above, with generic names, so it
  can be installed for any customer. Who approves credit notes is set on the email
  type: roles, people, or both.
- **1.4** added the Sales Dashboard, credit note requests to their approver, and the
  Sales Announcements channel.
- **1.3** made an RFQ email create an opportunity in CRM, with the quotation made
  from it, and added a mailbox per email type.
- **1.2** added Arabic and the language switch.
- **1.1** added the customer emails and the sales email types.
- **1.0** added the sales flows and roles.

Versions up to 1.4 were one add-on with other technical names. A database of those
versions is not upgraded by 2.0: install the three add-ons on a new database.

## What an admin configures

All of this is under **Sales → Configuration → Sales Flows and Roles**.

**Sales Roles** (managed by users with the Access Rights admin right). A role is a
real Odoo access group, created with the role. Each role has:

- its **users** (also editable on the user form, under Access Rights → Sales Roles,
  and shown in the Sales Roles column of the users list; the Role column there is
  Odoo's own level of access: Light, User or Administrator);
- the **access rights** it grants, e.g. Sales / User: Own Documents Only or All
  Documents;
- the **menus** it opens;
- in debug mode, its own **model access** rules.

A person can hold several roles.

Give each user a **Timezone**, on the **Calendar** tab of the user form (Settings →
Users), or of My Preferences in the avatar menu; e.g. Asia/Riyadh. Activities
are due "today" where their user is: without one, an email that arrives after
midnight is due the day before.

**Sales Flows** (managed by Sales administrators). A flow has:

- **Steps:** name and order; who does each step (the quotation's salesperson, a
  role, or nobody while waiting for the customer); the activity that person gets;
  the instructions shown on the quotation; whether the quotation can be emailed at
  that step, and which step it moves to once emailed; folded in the step bar; final.
  A step also has:
  - an **Opportunity Stage**: when a quotation reaches the step, its opportunity
    moves to that stage;
  - a **Process** (RFQ or Purchase Order) and **Approval**: they place the step's
    quotations on the Sales Dashboard.
- **Buttons**, which move a quotation from some steps to another:
  - **Who can use it:** the quotation's salesperson, and/or some roles.
  - **What it checks:** products on the quotation, approved prices, the
    customer's PO number, the PO document.
  - **What it does:** move only, approve the prices, confirm the order, or email
    the customer with a template. It can also ask for a reason.
  - **Routing:** "if prices need approval, go to" another step.
  - **Only When:** a filter on the quotation, for example amount above a limit.
- **Flow options:** check prices against the price list (and whether products not
  in the price list need approval), and which roles get a copy when the quotation
  is emailed.

**Sales Teams**, Sales Flow tab: the team's flow, and the person for each role.
When a team has no one set for a role and the role has a single user, that user
is used. With `sale_email`, the same tab has the team's **customer email address**
(for example `sales@` your email domain) and the role that gets emails no rule
sorts (the Sales Admin in the starting data).

**Customer Email Types** (Sales administrators): the kinds of email customers send
(RFQ, SDS, COA, TDS, complaint, GRN and the rest in the starting data). Each has:

- its **rules**: one per line, words separated by `+` must all be in the email,
  for example `grn + approval`. Rules are matched as whole words, case ignored,
  in any language (the starting rules are English and Arabic). Words in the subject
  count double, and the best match wins;
- **who handles it**: the customer's salesperson, or a role. The fallback role is
  used when the customer has no salesperson;
- the **activity** the handler gets, roles that are told (the Sales Manager for
  complaints), and whether the email **creates an opportunity** (RFQ);
- **Follows Up an Opportunity** (Follow-up for Quotation in the starting data): an
  email that names no quotation is linked to the customer's open opportunity and
  its quotation, and logged in their history. When the customer has several open
  opportunities, it is the one named in the email's subject; when that isn't clear
  either, the handler chooses the opportunity on the email;
- **Kept on the Customer** (Customer Information and Location): the email and its
  files are also logged on the customer's record, so the registration certificate
  and the address documents a customer sends are kept there. The handler's activity
  is "Update the customer's information": the registration number goes in the
  customer's Company ID (the button next to Tax ID) and the address in the address
  fields, both standard Odoo.

**Outgoing Email Types** (Sales administrators): the kinds of sales email the
company sends. Each has the document it is sent from (quotation, customer, invoice
or customer email), its template, and whether it goes **to the customer** (the usual
email window, with the template) or **to colleagues** (an internal note, emailed).
A type to colleagues has:

- **To Roles:** the team's people with these roles get it, such as the Sales Admin
  for PO for Processing;
- **To People:** these people get it as well, whatever their role: one person or
  several;
- an **Activity** each of them gets, when they are asked to do something.

To send a type to a group of your own, create a Sales Role for it (for example
Purchasing), put its people in it, and choose it in To Roles. While a type has
neither roles nor people, the sender chooses who gets it: that is how **Request for
Ordering** starts.

**Who approves credit notes** is set this way, on the type **Request for CN (Credit
Note)**: put the approvers in To Roles, in To People, or in both. Each approver gets
the email and the activity "Approve the credit note". The starting data sends it to
the Sales Manager role. Sales administrators change it; so does anyone with a role
that grants Sales / Administrator.

**Follow-ups as activities.** `sale_email` adds two activity types: **Follow-up on
Email Response**, on a customer, due after 3 days; and **Follow-up on Collection**,
on an invoice, due after 7 days. Each offers its email when it is due. Change their
delays and templates under Settings → General Settings → Discuss → Activity Types.

The templates are under Settings → Technical → Email Templates; those of emails to
colleagues are named "Sales (internal): …".

Announcements and personnel matters are not sales emails. Announcements are posted
in the **Sales Announcements** channel (Discuss), which every sales user is in.
Personnel matters stay outside the sales workflow.

**The login page** (`web_login_branding`) takes everything from the company, under
Settings → Companies:

- its **name** (also the browser tab's title) and **logo**, shown on a white badge
  at the top of the panel;
- its **website**, **email** and **phone**, at the foot of the panel, each only when
  it is set, beside a "© year name" line;
- under **Configure Document Layout** (Settings → General Settings → Companies): its
  **Tagline**, shown under the name, translated per language; and its two
  **Colors**: the first for the panel, the button and the links, the second for the
  short line above the name, the glow in the panel's corner and the dot on its rings.
  The same colors and tagline are used on printed quotations.

On a wide screen the panel is beside the form, and the page is exactly as high as
the window: no scroll, also on a low laptop screen or with the browser's zoom up
(the form side scrolls on its own only when the window is lower than the form).
On a phone, the panel is a band with the logo and name, and the form's card overlaps
it. Reset password, sign up and the two-factor code share the layout. Without a
primary color, the page uses Odoo's. With the Website app installed, the Website's
login page applies instead.

For an internal system, set **Customer Account** to **On invitation** (Settings →
General Settings → Permissions), so the login page doesn't offer "Don't have an
account?" to outsiders.

**Mail servers** are records in the database, not code or configuration files: an
administrator adds and changes them from the screens at any time.

- **Settings → General Settings → Emails**: tick **Use Custom Email Servers**; under
  **Use an Outlook Server**, the **ID** and **Secret** of the company's Microsoft app
  and its **Tenant** (`mail_server_admin`): `common` for work and personal accounts,
  `organizations` for work accounts, `consumers` for personal accounts (Outlook.com,
  Hotmail), or the organization's tenant ID for an app made for it only. On Odoo
  Community the ID and Secret are required. Gmail works the same way, with a Google
  app.
- **A salesperson's own mailbox** (`mail_server_admin`): on their user form
  (Settings → Users), Preferences tab, **Outgoing Mail Server: Outlook** (or Gmail).
  The provider's sign-in opens; the salesperson's own account goes in, typed by them
  or by the administrator. Their emails are then sent from their mailbox and kept in
  its Sent Items. The salesperson can do the same in their own **My Preferences**,
  and **Test Connection** checks it. Their Odoo email must be their real address.
- **The company's mailboxes** (e.g. the sales team's address): Settings → Technical
  → **Outgoing** and **Incoming Email Servers**, Authentication **Outlook OAuth**,
  username the mailbox's address, then **Connect your Outlook account**. Incoming
  servers are read every 5 minutes.
- **Any other provider** (username and password): Settings → Technical → Outgoing
  Email Servers, with the person's address (or a whole domain) as **From Filter**:
  Odoo sends each email through the server whose filter matches its sender.

**Email translation** (`mail_translate`): Settings → General Settings → Discuss →
**Translate Emails**.

- **Service:** Claude (from Anthropic) or Gemini (from Google). **Not used** turns
  translation off; Translate then doesn't show.
- **API Key:** the key of the company's own account with that service. The account
  pays for the translations. Claude needs the Python package `anthropic` on the
  server (in `requirements.txt`); Gemini needs nothing more.
- **Model:** each service starts with one (`claude-haiku-5-5`, `gemini-3.8-flash`);
  change it to use another of the service's models.
- **Test Translation** translates a sample with what is on the screen, saved or
  not, and shows the result.
- The text of an email is sent to the service when someone translates it, and to
  nothing else. Only internal users can translate.

## What users see

- The quotation shows a step bar, who it is waiting for, and the step's instructions.
- Its buttons are built from the flow, and each person sees only the ones they
  may use. The server checks every button again when it is clicked.
- Each move marks the previous activity done, gives the next person an activity,
  and is recorded in the **Step History** (Sales Steps tab). Step History follows
  quotation access: a rep sees only the history of their own quotations.
- **Sales → Orders → Waiting for Me** lists what is waiting for the user or for
  their role.
- If a flow has a button that confirms the order, the usual Confirm button is
  hidden and blocked. The Send button only works at steps that allow emailing.
- Teams without a flow work as standard Odoo.

**Customer emails** (Sales → Emails → Customer Emails):

- **Mailboxes:** on the left, one mailbox per customer email type, with its number
  of emails. A mailbox lists all its emails: to do in bold, done in grey. Filter
  with To Do, Done or My Emails. Each email keeps its history in the chatter: the
  customer's email, replies, notes and activities. A type's **Emails** button
  (Customer Email Types) opens its mailbox.
- An email to a team's address becomes a customer email. It is sorted into a type
  (the form shows the rule that matched), and its customer is found from the
  sender. Its quotation, order and invoice are found from the numbers in it: our
  number, the customer's PO or RFQ number, an invoice or delivery number. Their
  chatter gets the email and the customer's replies as internal notes, so a
  quotation's history shows what the customer wrote about it.
- It goes to its handler, who gets an activity. **My Emails** shows the emails
  assigned to the user and those waiting for their role. A rep with "Own Documents
  Only" sees only emails assigned to them or to no one, and the emails of their
  own customers and quotations.
- **Translate** (with translation set up): on a customer email, the subject and
  body in the user's language, in the Translation tab, with the language it was
  translated from; on any message in a chatter (its … menu), the same in place of
  the message; in the email window, the subject and body turned into the language
  beside the button (the recipients' by default) before sending, and **Undo
  Translation** to bring back what was written. Earlier emails quoted in one are
  left out. Names, numbers, amounts, dates and links stay as they are.
- Emails forwarded by a colleague are filed under the forwarded email's sender.
  A customer's reply to a done email reopens it.
- An **RFQ email creates an opportunity** (see The RFQ in CRM below), and the email
  is done: the work goes on in the opportunity.
- Changing the type or the customer by hand assigns the email again; sorting it as
  an RFQ by hand creates its opportunity. **Sort Again** applies changed rules.
- Customers, opportunities, quotations and invoices have a **Customer Emails**
  smart button.

**The RFQ in CRM:**

1. The RFQ email arrives on the team's address and creates an **opportunity** for
   the customer's salesperson, with the email and its files, and an activity
   "Create the quotation and give the item codes". A new customer's opportunity
   keeps the sender's name and address; an unknown customer's RFQ goes to the
   Sales Admin, who refers it by changing the opportunity's salesperson (the
   activity goes with it).
2. The salesperson clicks **New Quotation** on the opportunity (standard Odoo). The
   quotation gets the RFQ email and its files, starts the sales flow at Item Codes,
   and the opportunity's activity is done.
3. The opportunity follows the quotation: **New RFQ → Quotation in Preparation →
   Quotation Sent → PO Received → Won**. `sale_flow` renames the standard stages
   New, Qualified and Proposition on install, and adds PO Received (CRM →
   Configuration → Stages).
4. Follow-ups that reply to the RFQ, or name the quotation, are logged on the
   opportunity too. So is a Follow-up for Quotation that does neither, when it is
   clear which opportunity it is about: the customer's only open one, or the one
   named in its subject.

**Sending** (Send Sales Email, in the Actions menu of a quotation, customer or
invoice, and on a customer email): choose the email type. Customer emails open the
email window with the template filled in. "Sending Quotation" uses the quotation's
own Send button, so it follows the flow. Emails to colleagues open with the
recipients, text and documents (the PO, or the customer's attachments) ready.
**Sales → Emails → Sent Emails** lists everything sent this way, with a mailbox
on the left for each outgoing type.

**Following up later:** on a customer or an invoice, click **Activities** and
choose Follow-up on Email Response or Follow-up on Collection. The due date is
filled in from the type's delay. When it is due, the activity shows its email:
**Preview** opens it to edit before sending, **Send Now** sends it as it is. Either
way it is listed in Sent Emails under its type.

**Sales → Dashboard** (a standard Odoo board) shows the opportunities by CRM stage,
the RFQ status (quotations by step), the pending approvals (price and order
approvals, and who they wait for) and the PO pipeline (orders by step). A bar opens
its quotations. Reps see their own quotations; the other roles see all. Each user
can rearrange, fold or close the panels for themselves.

## Languages

The add-ons are written in English and come with Arabic. They work with any
language Odoo has: only the texts of these add-ons need a translation file.

- **Activating a language:** Settings → Languages, or `--load-language` when
  creating the database (see Running it locally). The add-ons don't activate a
  language by themselves.
- **The default language** of a new database is the first one of `--load-language`:
  `en_US,ar_001` gives English by default with Arabic as the second language.
  `ar_001` alone gives a database in Arabic only, where every user starts in Arabic
  and English is not active.
- **The switch** (`web_language_switch`): with two active languages, the top bar
  shows the other one, written in that language (**الْعَرَبيّة** for English users,
  **English** for Arabic users). One click changes the user's language and reloads
  the page, right to left when the language is. With more than two languages, the
  switch shows the user's language and opens the list of the others. Users can also
  change it in My Preferences.
- **New contacts get the company's language**, not the language of the user who
  creates them (which changes with the switch). An admin can change this default
  in debug mode, under Settings → Technical → Actions → User-defined Defaults
  (Contact, Language).
- **Arabic** covers every screen, step, button, role, email type and email template
  of the add-ons. Arabic screens read right to left.
- **Emails to customers** use the customer's language (Language on the customer
  form): Arabic emails read right to left. **Emails to colleagues** use the
  sender's language.
- **Server requirement:** right-to-left languages need `rtlcss` on the Odoo server,
  which turns the styles right to left: install Node.js, then
  `npm install -g rtlcss`. Without it, Arabic text shows in a left-to-right layout.
- **Translations** are in each add-on's `i18n/ar.po`. After adding texts, export the
  template and translate the new entries:
  `$PY $BIN i18n export -c odoo.conf -d sales_test sale_flow sale_email web_language_switch`
  (writes each `i18n/<add-on>.pot`). A test fails while a text has no Arabic.
- **CRM stage names:** `sale_flow` names the renamed CRM stages in each active
  language it has a translation for, also when the language is activated later.

## The starting flow (RFQ to Sales Order)

| Step | Done by | Buttons |
|---|---|---|
| Item Codes | salesperson | Item Codes Ready (salesperson, Sales Admin) |
| Pricing | Sales Admin | Submit for Check → Rep Check, or Price Approval if prices need it |
| Price Approval | Marketing Manager | Approve Prices · Send Back |
| Rep Check | salesperson | Checked, Ready to Send · Send Back |
| Ready to Send | salesperson | Send (Sales Admin in Cc) → Sent to Customer · PO Received · Revise |
| Sent to Customer | customer | PO Received (needs the PO number) · Revise |
| PO Check / PO Clarification | salesperson | Go Signal · Ask Customer to Clarify (email) · Revise |
| Go Signal | Sales Admin | Generate SO · Revise |
| SO Approval | Sales Manager | Approve SO (confirms the order) · Send Back |
| Approved | — | — |

## Setting it up for a new customer

1. Install the add-ons on the customer's database and activate their languages.
   Give the company its name, logo, tagline and colors (see The login page above).
2. Sales Roles: rename or add roles, and put the customer's people in them.
3. Sales Flows: change the starting flow's steps and buttons, or create another flow.
4. Sales Teams: choose the flow, the person for each role, and the team's customer
   email address.
5. Customer and Outgoing Email Types: keep the ones the customer uses, archive the
   others, set who handles each and who gets each email to colleagues (who approves
   credit notes, who orders), and adapt the templates' wording.
6. Mail servers: the customer's Microsoft (or Google) app in Settings, the team's
   mailbox, and each salesperson's own (see Mail servers above).

## Running it locally

```bash
cp odoo.conf.example odoo.conf   # then set the database and admin passwords
export TZ=UTC MSYS_NO_PATHCONV=1   # Windows / Git Bash
PY=F:/samad/rental-mangement-odoo/.venv/Scripts/python.exe
BIN=F:/samad/rental-mangement-odoo/odoo/odoo-bin
ADDONS=sale_flow,sale_email,web_language_switch,web_login_branding,mail_server_admin,mail_translate,sale_email_translate

# Dev database in English and Arabic, with demo data (users khalid, omar, noura, faisal, hassan;
# password in scripts/demo_data.py)
$PY $BIN -c odoo.conf -d sales_dev --load-language=en_US,ar_001 -i $ADDONS --stop-after-init
$PY $BIN shell -c odoo.conf -d sales_dev --no-http < scripts/demo_data.py
$PY $BIN shell -c odoo.conf -d sales_dev --no-http < scripts/demo_emails.py
$PY $BIN -c odoo.conf          # http://localhost:8072

# After changing an add-on: update it (-u) in an existing database
$PY $BIN -c odoo.conf -d sales_dev -u $ADDONS --stop-after-init

# Tests (a separate database, and a port of their own so the dev server can stay up;
# -i the first time, -u after)
$PY $BIN -c odoo.conf -d sales_test --db-filter='^sales_test$' --http-port=8099 -i $ADDONS \
    --test-enable --test-tags /sale_flow,/sale_email,/web_language_switch,/web_login_branding,/mail_server_admin,/mail_translate,/sale_email_translate \
    --stop-after-init
```

Run the commands from the repository's root: `odoo.conf` names the `addons` and
`data` folders relative to it.

`PY` above is the Python environment shared with the rental project. To make one
for this project instead, run `python -m venv .venv`, then
`.venv/Scripts/python.exe -m pip install -r requirements.txt`, and point `PY` to
it. `requirements.txt` is Odoo 20's own list plus what the browser tests and email
translation by Claude need.

`scripts/demo_data.py` creates five users for the four roles, chemical products, a
price list, three customers and six quotations waiting at different steps.
`scripts/demo_emails.py` receives nine sample customer emails through the mail
gateway (English and Arabic), so they are sorted, assigned and linked as real ones
would be.

To receive real email, set an email domain (Settings → General Settings → Emails)
and the team's address, and point that domain's mail to Odoo. Or add an incoming
mail server (Settings → Technical → Incoming Mail Servers) that creates Customer
Emails.

## Tests

- `sale_flow/tests/test_sale_flow.py` covers:
  - the starting flow, its roles, price approval, emailing and PO clarification;
  - Send Back and Revise;
  - an admin adding a role, a step and a button;
  - roles assigned on the user form, and shown in the users list;
  - button conditions, a flow without an approval button, and the setup checks.
- `sale_flow/tests/test_sale_flow_dashboard.py` covers the dashboard's panels and
  menu, and a quotation moving through them as it goes through the flow.
- `sale_flow/tests/test_sale_flow_i18n.py` covers the Arabic of the flow's screens,
  the CRM stage names in a language activated later and in a database without
  English, and that every text has its Arabic.
- `sale_flow/tests/test_sale_flow_ui.py` opens a quotation in Chrome as each role,
  then the setup screens and the Sales Dashboard.
- `sale_email/tests/test_sale_email.py` covers:
  - sorting into the types, English and Arabic rules, whole words;
  - assignment to the salesperson or role, unsorted emails, an admin adding a type;
  - the mailboxes of Customer Emails and Sent Emails;
  - an RFQ email through the gateway to its opportunity, then the quotation made
    from it, and the opportunity's stages up to Won; unknown senders, forwards,
    replies, links to quotations and invoices, the history in their chatter, and
    access for reps;
  - activities due today in their user's timezone, for an email after midnight;
  - sending: templates from the quotation, the flow's PO clarification, Sending
    Quotation, emails to colleagues, invoice and customer emails, the credit note
    request to its approvers (a role, one person, several people), Request for
    Ordering to the people the sender or the admin chooses, the announcements
    channel, setup checks;
  - a follow-up for a quotation on the customer's open opportunity and its
    quotation: one or several open opportunities, a lost one, an unknown sender,
    sorted by hand;
  - customer information kept on the customer's record with its files: replies,
    an unknown sender, sorted by hand;
  - the two follow-up activity types: their delay, and their email sent from the
    activity and listed under its type.
- `sale_email/tests/test_sale_email_i18n.py` covers the Arabic of the email
  screens, customer emails in the customer's language, colleague emails in the
  sender's, and that every text has its Arabic.
- `sale_email/tests/test_sale_email_ui.py` opens the email screens and the Send
  Sales Email window in Chrome.
- `web_language_switch/tests/test_language_switch.py` covers the default language
  of new contacts, the switch on the server, the languages' names, and in Chrome:
  one click with two languages (an Arabic user right to left, then an English
  user), and the list with three languages.
- `web_login_branding/tests/test_login_branding.py` covers the login page in the
  company's name, logo, tagline, colors, website, email and phone, a company without
  any of these, logging in through the page, the reset password page, the page in
  Arabic (right to left), and that every text has its Arabic.
- `mail_server_admin/tests/test_mail_server_admin.py` covers the tenant in Settings
  (a name, a tenant ID, a whole endpoint, back to common, wrong values) and the
  Outlook sign-in address it makes; an administrator setting up and testing a
  salesperson's mail server, users setting up their own, a non-administrator kept
  from another user's; that every text has its Arabic; and in Chrome, the Outgoing
  Mail Server editable on a salesperson's form for an administrator.
- `mail_translate/tests/test_mail_translate.py` covers, with the service imitated
  (no request leaves the test):
  - Translate hidden until set up, the settings, and Test Translation;
  - the instructions (meaning and tone, names and numbers kept, never following the
    email's own instructions), emails already in the language, quoted earlier
    emails left out, embedded images put back, and each error of the services;
  - the requests sent to Gemini and to Claude, and the service chosen in Settings;
  - the chatter: Translate for internal users only, each message translated once
    per language, through Odoo's own translate address;
  - the email window: into the recipients' language, Undo, a mass email not
    translated;
  - an Arabic reader, and that every text has its Arabic.
- `sale_email_translate/tests/test_sale_email_translate.py` covers a customer
  email translated into its reader's language and kept until the email changes,
  one already in the reader's language, an Arabic reader, and that every text has
  its Arabic.

## Technical notes

- Names follow Odoo's: models `sale.flow`, `sale.flow.step`, `sale.flow.transition`,
  `sale.flow.role`, `sale.flow.log`, `sale.email`, `sale.email.type`; fields added
  to Odoo's models start with `sale_flow_` or `sale_email_`.
- The buttons are added to the quotation form in `sale.order._get_view`, after the
  hidden field `sale_flow_transition_ids`. That field holds the buttons the current
  user can use now, and the view cache is cleared when buttons change.
- Changing a team's flow restarts that team's open quotations at the new flow's
  first step.
- Flows, roles, email types, templates and the starting data are `noupdate`, so
  changes made in the database survive add-on updates. A database installed
  before an update keeps its old template texts. What a version adds to the
  starting data is set on existing databases by its script in
  `sale_email/migrations`.
- Customer emails are the `sale.email` model (with chatter and activities). The
  team address is a mail alias on that model with the team as default. Emails sent
  with an email type are tagged on the message (`sale_email_type_id`).
- `sale_email` hooks into `sale_flow` through overrides only: `sale_flow` knows
  nothing about emails by type, and works without it.
- Email translation is `mail.translator`; each service is a file in
  `mail_translate/tools`. The chatter uses Odoo's own Translate action and its
  cache (`mail.message.translation`). Another add-on offers Translate on its own
  records with `mail.translation.mixin`, as `sale_email_translate` does on
  `sale.email`. The settings are system parameters `mail_translate.provider`,
  `.api_key` and `.model`.

## Next versions

- Email sorting by AI, for emails the rules don't sort.
