/**
 * @NApiVersion 2.1
 * @NScriptType ClientScript
 * @NModuleScope SameAccount
 */

/**
 * MRD | Print CS
 *
 * Purpose
 * -------
 * Button handler attached by mrd_ue_xyz_print_button.js. Opens the print Suitelet for the
 * current record in a new tab.
 */
define(['N/currentRecord', 'N/url'], (currentRecord, url) => {

    const SUITELET_SCRIPT_ID = 'customscript_mrd_sl_xyz_print';
    const SUITELET_DEPLOYMENT_ID = 'customdeploy_mrd_sl_xyz_print';

    const pageInit = () => {};

    /**
     * Button handler named in the UE addButton functionName. Opens the print Suitelet.
     */
    const printRecord = () => {
        try {
            const rec = currentRecord.get();
            if (!rec.id) {
                return;
            }

            const suiteletUrl = url.resolveScript({
                scriptId: SUITELET_SCRIPT_ID,
                deploymentId: SUITELET_DEPLOYMENT_ID,
                params: { recordid: rec.id }
            });

            window.open(suiteletUrl, '_blank');
        } catch (e) {
            log.error({ title: 'Error in printRecord', details: e });
        }
    };

    return { pageInit, printRecord };
});
