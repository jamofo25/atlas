/**
 * @NApiVersion 2.1
 * @NScriptType UserEventScript
 * @NModuleScope SameAccount
 */

/**
 * MRD | Order Default UE
 *
 * Purpose
 * -------
 * Copies a default value from a lookup saved search onto the saved sales order.
 *
 * Flow
 * ----
 * afterSubmit - on CREATE and EDIT, finds the matching lookup row for the customer and
 *               writes the value with submitFields. Skips the write when the value is
 *               already correct, so the script never re-saves on every edit.
 *
 * Script Parameters
 * -----------------
 * custscript_mrd_xyz_search   (List/Record - Saved Search)
 *     Lookup search. Columns must be labeled: internal_id, default_value.
 */
define(['N/record', 'N/runtime', 'SuiteScripts/Meridian/CommonFunctions/mrd_common_functions'],
    (record, runtime, meridianFunctions) => {

    const PARAM_SEARCH = 'custscript_mrd_xyz_search';
    const FIELD_DEFAULT = 'custbody_mrd_xyz_default';

    /**
     * @param {Object} scriptContext
     * @param {Record} scriptContext.newRecord - New record
     * @param {Record} scriptContext.oldRecord - Old record
     * @param {string} scriptContext.type - Trigger type
     */
    const afterSubmit = (scriptContext) => {
        if (scriptContext.type !== scriptContext.UserEventType.CREATE &&
            scriptContext.type !== scriptContext.UserEventType.EDIT) {
            return;
        }

        try {
            const newRecord = scriptContext.newRecord;
            const searchId = runtime.getCurrentScript().getParameter({ name: PARAM_SEARCH });
            if (meridianFunctions.isNullOrEmpty(searchId)) {
                throw new Error(`Missing script parameter: ${PARAM_SEARCH}`);
            }

            const customerId = newRecord.getValue({ fieldId: 'entity' });
            if (meridianFunctions.isNullOrEmpty(customerId)) {
                return;
            }

            const results = meridianFunctions.getSavedSearchData(searchId, [
                { Name: 'internalid', Operator: 'anyof', Values: [customerId] }
            ]);
            if (!results.length) {
                log.audit('No matching lookup row', { recordId: newRecord.id, customerId });
                return;
            }

            const defaultValue = results[0].default_value_value;
            if (String(newRecord.getValue({ fieldId: FIELD_DEFAULT }) || '') === String(defaultValue || '')) {
                return;
            }

            record.submitFields({
                type: newRecord.type,
                id: newRecord.id,
                values: { [FIELD_DEFAULT]: defaultValue },
                options: { enableSourcing: false, ignoreMandatoryFields: true }
            });
            log.audit('Default value written', { recordId: newRecord.id, defaultValue });
        } catch (e) {
            log.error('Error in afterSubmit', e);
        }
    };

    return { afterSubmit };
});
