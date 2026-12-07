import { Component, usePlugin } from "@odoo/owl";
import { ORM } from "@web/core/orm_plugin";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { useService } from "@web/core/utils/hooks";

/**
 * English or Arabic in one click. The top bar shows the other language, written in
 * that language, and the page reloads in it.
 */
export class SedresLanguageSwitch extends Component {
    static template = "sedres_sales.LanguageSwitch";

    setup() {
        this.orm = usePlugin(ORM);
        this.action = useService("action");
    }

    get isArabic() {
        return (user.context.lang || "").startsWith("ar");
    }

    // Not translated: each language is named in its own language.
    get label() {
        return this.isArabic ? "English" : "العربية";
    }

    async switchLanguage() {
        const action = await this.orm.call("res.users", "sedres_switch_language", []);
        await this.action.doAction(action);
    }
}

registry
    .category("systray")
    .add("sedres_sales.language_switch", { Component: SedresLanguageSwitch }, { sequence: 2 });
