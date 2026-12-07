import { Component, usePlugin } from "@odoo/owl";
import { Dropdown } from "@web/core/dropdown/dropdown";
import { DropdownItem } from "@web/core/dropdown/dropdown_item";
import { ORM } from "@web/core/orm_plugin";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { useService } from "@web/core/utils/hooks";
import { session } from "@web/session";

/**
 * Change the language in one click. With two active languages, the top bar shows the
 * other one, written in that language; with more, it opens their list. The page
 * reloads in the chosen language.
 */
export class LanguageSwitch extends Component {
    static template = "web_language_switch.LanguageSwitch";
    static components = { Dropdown, DropdownItem };

    setup() {
        this.orm = usePlugin(ORM);
        this.action = useService("action");
        // Not translated: each language is named in its own language.
        this.languages = (session.language_switch || []).map(([code, label]) => ({ code, label }));
    }

    get current() {
        return this.languages.find((language) => language.code === user.context.lang);
    }

    get others() {
        return this.languages.filter((language) => language.code !== user.context.lang);
    }

    /** The language to switch to in one click, when there are only two. */
    get other() {
        return this.others.length === 1 ? this.others[0] : null;
    }

    /** "ar_001" as the lang attribute "ar": the browser picks the font of the language. */
    htmlLang(code) {
        return code.split("_")[0];
    }

    async switchTo(code) {
        const action = await this.orm.call("res.users", "switch_language", [code]);
        await this.action.doAction(action);
    }
}

registry
    .category("systray")
    .add("web_language_switch.language_switch", { Component: LanguageSwitch }, { sequence: 2 });
