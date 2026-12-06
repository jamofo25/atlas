/**
 * @NApiVersion 2.1
 * @NScriptType ClientScript
 * @NModuleScope SameAccount
 */

/**
 * ZY | Item Default CS
 *
 * Purpose
 * -------
 * Defaults the item on a sales order line from a customer part number, blocks the save
 * when a header field is missing, and shows a non-blocking banner after a lookup.
 * Keep this script light: no record loads, no large searches.
 *
 * Flow
 * ----
 * pageInit      - remembers the form mode.
 * fieldChanged  - customer part number on the item sublist: looks up the item through the
 *                 parameterized saved search and sets it on the current line.
 * saveRecord    - blocks the save with a dialog when the memo is empty on create.
 *
 * Script Parameters
 * -----------------
 * custscript_zy_xyz_cpn_search   (List/Record - Saved Search)
 *     Part number search. Columns must be labeled: item. Filtered at runtime by name and subsidiary.
 */
define(['N/runtime', 'N/ui/dialog', 'N/ui/message', 'SuiteScripts/Zypheryon/CommonFunctions/zy_common_functions'],
    (runtime, dialog, message, zypheryonFunctions) => {

    const PARAM_CPN_SEARCH = 'custscript_zy_xyz_cpn_search';
    const FIELD_CPN = 'custcol_zy_xyz_cpn';
    const BANNER_DURATION_MS = 5000;

    let recordMode = null;

    /**
     * Shows a non-blocking banner.
     * @param {string} title
     * @param {string} text
     */
    const showBanner = (title, text) => {
        message.create({ title, message: text, type: message.Type.INFORMATION }).show({ duration: BANNER_DURATION_MS });
    };

    /**
     * @param {Object} scriptContext
     * @param {Record} scriptContext.currentRecord - Current form record
     * @param {string} scriptContext.mode - The mode in which the record is being accessed
     */
    const pageInit = (scriptContext) => {
        try {
            recordMode = scriptContext.mode;
        } catch (e) {
            log.error({ title: 'Error in pageInit', details: e });
        }
    };

    /**
     * @param {Object} scriptContext
     * @param {Record} scriptContext.currentRecord - Current form record
     * @param {string} scriptContext.sublistId - Sublist name
     * @param {string} scriptContext.fieldId - Field name
     */
    const fieldChanged = (scriptContext) => {
        try {
            if (scriptContext.sublistId !== 'item' || scriptContext.fieldId !== FIELD_CPN) {
                return;
            }

            const rec = scriptContext.currentRecord;
            const cpnText = rec.getCurrentSublistText({ sublistId: 'item', fieldId: FIELD_CPN });
            const subsidiary = rec.getValue({ fieldId: 'subsidiary' });
            if (zypheryonFunctions.isNullOrEmpty(cpnText) || zypheryonFunctions.isNullOrEmpty(subsidiary)) {
                return;
            }

            const searchId = runtime.getCurrentScript().getParameter({ name: PARAM_CPN_SEARCH });
            if (zypheryonFunctions.isNullOrEmpty(searchId)) {
                throw new Error(`Missing script parameter: ${PARAM_CPN_SEARCH}`);
            }

            const results = zypheryonFunctions.getSavedSearchData(searchId, [
                { Name: 'name', Operator: 'is', Values: cpnText },
                { Name: 'custrecord_zy_xyz_subsidiary', Operator: 'anyof', Values: subsidiary }
            ]);

            if (results.length) {
                rec.setCurrentSublistValue({ sublistId: 'item', fieldId: 'item', value: results[0].item_value });
                showBanner('Item defaulted', `Item set from customer part number "${cpnText}".`);
            }
        } catch (e) {
            log.error({ title: 'Error in fieldChanged', details: e });
        }
    };

    /**
     * @param {Object} scriptContext
     * @param {Record} scriptContext.currentRecord - Current form record
     * @returns {boolean} true to allow the save, false to block it
     */
    const saveRecord = (scriptContext) => {
        try {
            if (recordMode !== 'create') {
                return true;
            }

            const memo = scriptContext.currentRecord.getValue({ fieldId: 'memo' });
            if (zypheryonFunctions.isNullOrEmpty(memo)) {
                dialog.alert({
                    title: 'Memo is required',
                    message: 'Enter a memo before saving this order.'
                });
                return false;
            }
            return true;
        } catch (e) {
            log.error({ title: 'Error in saveRecord', details: e });
            return true;
        }
    };

    return { pageInit, fieldChanged, saveRecord };
});
