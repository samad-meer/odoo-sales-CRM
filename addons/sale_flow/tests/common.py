import polib

from odoo.tools.misc import file_path
from odoo.tools.translate import TranslationModuleReader

ARABIC = 'ar_001'


def activate_language(env, code, modules):
    """Activate a language with its translations of `modules` only: quicker than the
    translations of every installed module."""
    env['res.lang']._activate_lang(code)
    env['ir.module.module'].search([('name', 'in', modules)])._update_translations(code)


def untranslated_texts(env, module, po_name, data_models=()):
    """The texts of `module` that its i18n/<po_name>.po doesn't translate. The texts of
    `data_models` aren't checked: they are records an admin may rename in the database."""
    po = [entry for entry in polib.pofile(file_path(f'{module}/i18n/{po_name}.po')) if entry.msgstr]
    translated = {entry.msgid for entry in po}
    # Texts of the Python code are only read from entries marked odoo-python.
    python = {entry.msgid for entry in po if 'odoo-python' in entry.comment}
    reader = TranslationModuleReader(env.cr, modules=[module])
    return sorted({
        source for source_module, ttype, name, _res_id, source, _value, comments in reader
        if source_module == module and source.strip()
        and source not in (python if 'odoo-python' in (comments or ()) else translated)
        and not (ttype == 'model' and name.split(',')[0] in data_models)
    })


# Waits until the form shows the field (opening the notebook tab first, if given).
FORM_LOADED_JS = """
const [want, tabLabel] = %s;
const start = Date.now();
const run = () => {
    const tab = tabLabel && [...document.querySelectorAll(".o_notebook .nav-link")]
        .find((a) => a.textContent.includes(tabLabel));
    if (tab && !tab.classList.contains("active")) {
        tab.click();
    }
    if (document.querySelector(`.o_form_view .o_field_widget[name="${want}"]`)) {
        console.log("test successful");
    } else if (Date.now() - start > 45000) {
        console.error("Field not shown: " + want);
    } else {
        setTimeout(run, 250);
    }
};
run();
"""
