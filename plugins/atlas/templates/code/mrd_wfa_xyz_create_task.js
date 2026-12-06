/**
 * @NApiVersion 2.1
 * @NScriptType WorkflowActionScript
 * @NModuleScope SameAccount
 */

/**
 * MRD | Create Follow-up WFA
 *
 * Purpose
 * -------
 * Scripted step for a SuiteFlow workflow: sets a follow-up flag on the record that
 * triggered the workflow action. Use a Workflow Action script only when the process
 * already lives in a SuiteFlow workflow.
 *
 * Flow
 * ----
 * onAction - reads the trigger record, writes the flag with submitFields.
 *
 * Script Parameters
 * -----------------
 * custscript_mrd_xyz_flag_value   (Free-Form Text)
 *     Value written to custbody_mrd_xyz_followup.
 */
define(['N/record', 'N/runtime', 'SuiteScripts/Meridian/CommonFunctions/mrd_common_functions'],
    (record, runtime, meridianFunctions) => {

    const PARAM_FLAG_VALUE = 'custscript_mrd_xyz_flag_value';
    const FIELD_FOLLOWUP = 'custbody_mrd_xyz_followup';

    /**
     * Defines the Workflow Action script trigger point.
     * @param {Object} scriptContext
     * @param {Record} scriptContext.newRecord - New record
     * @param {Record} scriptContext.oldRecord - Old record
     * @param {string} scriptContext.workflowId - Internal ID of workflow which triggered this action
     * @param {string} scriptContext.type - Event type
     * @param {Form} scriptContext.form - Current form that the script uses to interact with the record
     * @since 2016.1
     */
    const onAction = (scriptContext) => {
        try {
            const newRecord = scriptContext.newRecord;
            const flagValue = runtime.getCurrentScript().getParameter({ name: PARAM_FLAG_VALUE });
            if (meridianFunctions.isNullOrEmpty(flagValue)) {
                throw new Error(`Missing script parameter: ${PARAM_FLAG_VALUE}`);
            }

            record.submitFields({
                type: newRecord.type,
                id: newRecord.id,
                values: { [FIELD_FOLLOWUP]: flagValue },
                options: { enableSourcing: false, ignoreMandatoryFields: true }
            });
            log.audit('Follow-up flag set', { recordId: newRecord.id, flagValue });
        } catch (e) {
            log.error('Error in onAction', e);
            throw e;
        }
    };

    return { onAction };
});
