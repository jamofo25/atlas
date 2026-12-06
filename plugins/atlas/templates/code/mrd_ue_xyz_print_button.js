/**
 * @NApiVersion 2.1
 * @NScriptType UserEventScript
 * @NModuleScope SameAccount
 */

/**
 * MRD | Print Button UE
 *
 * Purpose
 * -------
 * Adds a Print button to the record in view mode. The button runs a function in the
 * attached client script, which opens the print Suitelet.
 *
 * Flow
 * ----
 * beforeLoad - VIEW only. Attaches the client script and adds the button.
 */
define([], () => {

    const BUTTON_ID = 'custpage_mrd_xyz_print';
    const CLIENT_SCRIPT_PATH = './mrd_cs_xyz_print.js';

    /**
     * @param {Object} scriptContext
     * @param {Record} scriptContext.newRecord - New record
     * @param {string} scriptContext.type - Trigger type
     * @param {Form} scriptContext.form - Current form
     */
    const beforeLoad = (scriptContext) => {
        if (scriptContext.type !== scriptContext.UserEventType.VIEW) {
            return;
        }

        try {
            scriptContext.form.clientScriptModulePath = CLIENT_SCRIPT_PATH;
            scriptContext.form.addButton({
                id: BUTTON_ID,
                label: 'Print (MRD)',
                functionName: 'printRecord'
            });
        } catch (e) {
            log.error('Error in beforeLoad', e);
        }
    };

    return { beforeLoad };
});
