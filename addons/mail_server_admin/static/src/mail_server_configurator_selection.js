import { patch } from "@web/core/utils/patch";
import { user } from "@web/core/user";
import { MailServerConfiguratorSelection } from "@mail/views/fields/mail_server_configurator_selection/mail_server_configurator_selection";

// The methods that set up and test a user's outgoing mail server. They act for the
// current user: from a user's form, they act for that user (an administrator's choice,
// checked on the server).
const USER_SERVER_METHODS = ["action_setup_outgoing_mail_server", "action_test_outgoing_mail_server"];

patch(MailServerConfiguratorSelection.prototype, {
    setup() {
        super.setup();
        const orm = this.orm;
        this.orm = Object.create(orm, {
            call: {
                value: (model, method, args = [], kwargs = {}) => {
                    if (model === "res.users" && USER_SERVER_METHODS.includes(method)) {
                        const context = { ...kwargs.context, mail_server_user_id: this.props.record.resId };
                        kwargs = { ...kwargs, context };
                    }
                    return orm.call(model, method, args, kwargs);
                },
            },
        });
    },

    /** An administrator also sets up the server of the user whose form is open. */
    get readonly() {
        return super.readonly && !(user.isSystem && this.props.record.resId);
    },
});
